#!/usr/bin/env python3
"""動画のショット長を ffmpeg のシーン検出で推定し、長すぎるショットと総尺を報告する。

使い方:
    python3 analyze_shots.py VIDEO [--target-seconds N] [--threshold 0.3]
                             [--warn 10] [--max 20] [--json]

シーン検出は推定。ディゾルブ・暗転・激しい手ブレで誤検出がありうる。
"""
import argparse
import json
import re
import shutil
import subprocess
import sys


TS_DELTA_THRESHOLD_SECONDS = 10


def probe_media(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=format_name,start_time,duration:stream=index,codec_type:"
         "stream_disposition=attached_pic,timed_thumbnails:program=program_id:"
         "program_stream=index", "-of", "json", path],
        capture_output=True, text=True, check=True,
    ).stdout
    metadata = json.loads(out)
    streams = metadata.get("streams", [])
    video_indexes = [
        stream["index"] for stream in streams
        if stream["codec_type"] == "video"
        and not stream.get("disposition", {}).get("attached_pic")
        and not stream.get("disposition", {}).get("timed_thumbnails")
    ]
    if not video_indexes:
        raise ValueError("映像トラックが見つからない")
    audio_indexes = {s["index"] for s in streams if s["codec_type"] == "audio"}
    format_info = metadata.get("format", {})
    transport_stream = "mpegts" in format_info.get("format_name", "").split(",")
    if transport_stream:
        # 同じ番組の映像と音声だけを、共通の再生時刻で扱う。
        for program in metadata.get("programs", []):
            members = {stream["index"] for stream in program.get("streams", [])}
            if video_indexes[0] in members:
                break
        else:
            raise ValueError("選択した映像が属する MPEG-TS 番組を特定できない")
        audio_indexes &= members
    return format_info, video_indexes, audio_indexes, transport_stream


def probe_packet_ranges(path, stream_indexes, *, check_clock=False):
    # DTS順に並ぶBフレームも、表示時刻（PTS）で範囲を求める。
    ranges = {}
    last_dts = {}
    previous_packet = None
    with subprocess.Popen(
        ["ffprobe", "-v", "quiet", "-fflags", "+genpts", "-show_entries",
         "packet=stream_index,pts_time,dts_time,duration_time,flags:packet_side_data=",
         "-of", "compact", path],
        stdout=subprocess.PIPE, text=True,
    ) as proc:
        for line in proc.stdout:
            section, *fields = line.rstrip("\n").split("|")
            if section != "packet":
                continue
            packet = dict(field.split("=", 1) for field in fields if "=" in field)
            index = int(packet["stream_index"])
            if index not in stream_indexes or "D" in packet.get("flags", ""):
                continue
            duration = packet.get("duration_time", "N/A")
            if check_clock and packet.get("dts_time", "N/A") != "N/A":
                dts = float(packet["dts_time"])
                previous, previous_end = last_dts.get(index, (dts, None))
                if dts < previous:
                    raise ValueError("MPEG-TS の時刻が途中で巻き戻るため、再生尺を計測できない")
                if (previous_end is not None
                        and round(dts - previous_end, 6) > TS_DELTA_THRESHOLD_SECONDS):
                    raise ValueError("MPEG-TS の時刻が途中で大きく進むため、再生尺を計測できない")
                if previous_packet is not None and previous_packet[0] != index:
                    _, packet_dts, packet_end = previous_packet
                    if (round(packet_dts - dts, 6) > TS_DELTA_THRESHOLD_SECONDS
                            or (packet_end is not None
                                and round(dts - packet_end, 6) > TS_DELTA_THRESHOLD_SECONDS)):
                        raise ValueError("MPEG-TS の映像と音声の時刻が大きく飛ぶため、再生尺を計測できない")
                dts_end = None if duration == "N/A" else dts + float(duration)
                last_dts[index] = dts, dts_end
                previous_packet = index, dts, dts_end
            pts = packet.get("pts_time", "N/A")
            if pts == "N/A":
                raise ValueError("映像・音声パケットの表示時刻を取得できない")
            start = float(pts)
            end = start if duration == "N/A" else start + float(duration)
            first, latest, latest_end, furthest_end = ranges.get(index, (start, start, end, end))
            if start > latest:
                latest, latest_end = start, end
            elif start == latest:
                latest_end = max(latest_end, end)
            ranges[index] = (min(first, start), latest, latest_end, max(furthest_end, end))
    if proc.returncode:
        raise RuntimeError("映像・音声の時刻を読み取れない")
    packet_ranges = {}
    for index, (first, latest, latest_end, furthest_end) in ranges.items():
        if latest_end <= latest:
            raise ValueError("最終映像・音声パケットの長さを取得できない")
        packet_ranges[index] = first, furthest_end
    return packet_ranges


def decode_to_null(path, *options):
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "repeat+level+info",
         "-xerror", "-dts_delta_threshold", str(TS_DELTA_THRESHOLD_SECONDS),
         "-i", path, *options, "-f", "null", "-"],
        capture_output=True, text=True,
    )
    # デマルチプレクサのエラーは、-xerror を指定しても終了コードに現れないことがある。
    error = re.search(
        r"^(?:\[[^\r\n\]]+ @ 0x[0-9a-fA-F]+\] )?\[(?:error|fatal|panic)\](?: |$)",
        proc.stderr, re.MULTILINE,
    )
    return proc.stderr, proc.returncode != 0 or error is not None


def detect_shot_starts(path, stream_index, threshold):
    # 先頭フレームとカット候補を ffmpeg の再生時刻で記録する。
    log, failed = decode_to_null(
        path, "-map", f"0:{stream_index}",
        "-vf", f"select='eq(n,0)+gt(scene,{threshold})',showinfo",
    )
    if failed:
        raise RuntimeError("映像を最後まで読み取れない。形式と破損を確認する。")
    starts = sorted({
        float(value) for value in re.findall(r"pts_time:([-+0-9.eE]+)\s", log)
    })
    if not starts:
        raise RuntimeError("映像の先頭を取得できない")
    return starts


def measure_loudness(path, stream_index=None):
    mapping = ["-map", f"0:{stream_index}"] if stream_index is not None else []
    log, failed = decode_to_null(path, *mapping, "-vn", "-af", "volumedetect")
    if failed:
        return {"error": "音量の測定に失敗"}
    mean = re.search(r"mean_volume:\s*(-?[0-9.]+) dB", log)
    peak = re.search(r"max_volume:\s*(-?[0-9.]+) dB", log)
    if not mean:
        return {"error": "音量の測定値を取得できない"}
    return {"mean_db": float(mean.group(1)), "max_db": float(peak.group(1)) if peak else None}


def fmt(t):
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:05.2f}"


def analyze(path, threshold, warn, hard_max, target):
    metadata, video_indexes, audio_indexes, transport_stream = probe_media(path)
    video_index = video_indexes[0]
    audio_index = min(audio_indexes) if transport_stream and audio_indexes else None
    starts = detect_shot_starts(path, video_index, threshold)
    origin = metadata.get("start_time", "N/A")
    origin = 0.0 if origin == "N/A" else float(origin)
    shifted = origin > 0
    indexes = {video_index}
    if audio_index is not None:
        indexes.add(audio_index)
    elif shifted and not transport_stream:
        indexes.update(video_indexes, audio_indexes)
    packet_ranges = probe_packet_ranges(path, indexes, check_clock=transport_stream)
    if video_index not in packet_ranges:
        raise ValueError("映像パケットの表示範囲を取得できない")
    first, end = packet_ranges[video_index]
    if transport_stream:
        # デコーダが映像だけを0に揃えても、先行する音声を含む共通の時刻に戻す。
        packet_origin = min(start for start, _ in packet_ranges.values())
        shift = (first - packet_origin) - starts[0]
        starts = [start + shift for start in starts]
        # MPEG-TS のコンテナ尺は推定値なので、実パケットの終端までを測る。
        duration = max(end for _, end in packet_ranges.values()) - packet_origin
    else:
        try:
            duration = float(metadata.get("duration", "N/A"))
        except ValueError:
            raise ValueError("動画の長さを取得できない")
    video_start = starts[0]
    video_end = video_start + (end - first)
    if shifted and not transport_stream:
        # コンテナが報告する duration が経過時間か絶対時刻かを、
        # 表示時刻を持つ映像・音声パケットの範囲を基準に判定する。
        packet_start = min(origin, min(start for start, _ in packet_ranges.values()))
        packet_end = max(end for _, end in packet_ranges.values())
        packet_duration = packet_end - packet_start
        if abs(duration - origin - packet_duration) < abs(duration - packet_duration):
            duration -= origin
        # 実パケットの終端を超える報告値と、コンテナ外の音声パディングを除く。
        duration = max(video_end, min(duration, packet_duration))
    bounds = [start for start in starts if start < video_end] + [video_end]
    shots = [
        {"index": i + 1, "start": bounds[i], "end": bounds[i + 1],
         "length": round(bounds[i + 1] - bounds[i], 2)}
        for i in range(len(bounds) - 1)
    ]
    result = {
        "file": path,
        "duration_seconds": round(duration, 2),
        "video_start_seconds": video_start,
        "video_end_seconds": video_end,
        "shot_count": len(shots),
        "mean_shot_seconds": round((video_end - video_start) / len(shots), 2),
        "threshold": threshold,
        "over_warn": [s for s in shots if warn < s["length"] <= hard_max],
        "over_max": [s for s in shots if s["length"] > hard_max],
        "warn_seconds": warn,
        "max_seconds": hard_max,
        "shots": shots,
    }
    result["audio"] = measure_loudness(path, audio_index) if audio_indexes else None
    if target is not None:
        result["target_seconds"] = target
        result["over_target_seconds"] = round(duration - target, 2)
    return result


def print_report(r):
    print(f"ファイル: {r['file']}")
    print(f"総尺: {fmt(r['duration_seconds'])} ({r['duration_seconds']}秒)")
    if "target_seconds" in r:
        diff = r["over_target_seconds"]
        if diff > 0:
            state = f"{diff}秒長い"
        elif diff < 0:
            state = f"{-diff}秒短い"
        else:
            state = "目標どおり"
        print(f"目標尺: {r['target_seconds']}秒 → {state}")
    start, end = r["video_start_seconds"], r["video_end_seconds"]
    if round(start, 2) != 0 or round(end, 2) != r["duration_seconds"]:
        print(f"映像の範囲: {fmt(start)}–{fmt(end)}（ショット計測の範囲）")
    print(f"ショット数（推定）: {r['shot_count']}  平均: {r['mean_shot_seconds']}秒")
    print(f"{r['max_seconds']}秒超: {len(r['over_max'])}本")
    for s in r["over_max"]:
        print(f"  #{s['index']} {fmt(s['start'])}-{fmt(s['end'])} {s['length']}秒")
    print(f"{r['warn_seconds']}秒超{r['max_seconds']}秒以下: {len(r['over_warn'])}本")
    for s in r["over_warn"]:
        print(f"  #{s['index']} {fmt(s['start'])}-{fmt(s['end'])} {s['length']}秒")
    a = r["audio"]
    if a is None:
        print("音声: トラックなし")
    elif "error" in a:
        print(f"音声: {a['error']}")
    else:
        notes = []
        if a["mean_db"] < -30:
            notes.append("小さい。スマホのスピーカーでは聞き取りにくい。平均-20dB前後まで上げることを検討")
        if a["max_db"] is not None and a["max_db"] >= -0.5:
            notes.append("ピークが0dB近く。音割れの可能性")
        note = f"（{' / '.join(notes)}）" if notes else ""
        print(f"音声: 平均 {a['mean_db']}dB / 最大 {a['max_db']}dB{note}")
    print("注意: シーン検出による推定値。ディゾルブ・暗転・手ブレで誤検出がありうる。")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video")
    ap.add_argument("--target-seconds", type=float)
    ap.add_argument("--threshold", type=float, default=0.3)
    ap.add_argument("--warn", type=float, default=10.0)
    ap.add_argument("--max", type=float, default=20.0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} が見つからない。インストールするか、素材リストから手動で判定する。")
    try:
        r = analyze(a.video, a.threshold, a.warn, a.max, a.target_seconds)
    except subprocess.CalledProcessError:
        sys.exit("解析に失敗: 動画として読めないファイル。形式と破損を確認する。")
    except (RuntimeError, ValueError) as e:
        sys.exit(f"解析に失敗: {e}")
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print_report(r)


if __name__ == "__main__":
    main()
