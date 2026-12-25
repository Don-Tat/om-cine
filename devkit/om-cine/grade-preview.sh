#!/usr/bin/env bash
# Silent SDR comparison preview for the OM-3 UHD 23.976 originals.
set -euo pipefail
profile=$1
source_file=$2
out=$3
dir=$(dirname "$0")
stream=$(ffprobe -v fatal -select_streams v:0 -show_entries stream=width,height,pix_fmt,color_range,color_space,color_transfer,color_primaries,avg_frame_rate -of csv=p=0 "$source_file")
case "$stream" in
  3840,2160,yuvj420p,pc,bt709,bt709,bt709,24000/1001)
    encoder=(-c:v libx264 -pix_fmt yuv420p); format=yuv420p ;;
  3840,2160,yuv420p10le,pc,bt2020nc,bt2020-10,bt2020,24000/1001)
    encoder=(-c:v libx265 -x265-params log-level=error -pix_fmt yuv420p10le); format=yuv420p10le ;;
  *) echo "Unexpected input tags $stream" >&2; exit 1 ;;
esac
ffmpeg -v fatal -nostdin -i "$source_file" -map 0:v:0 -an \
  -vf 'zscale=w=960:h=540:range=full:primaries=bt709:transfer=iec61966-2-1:matrix=gbr,format=gbrp16le,format=rgba64le' \
  -f rawvideo - | node "$dir/grade16.mjs" "$profile" 960 540 | \
  ffmpeg -v error -nostdin -n -f rawvideo -pix_fmt rgba64le -s 960x540 -r 24000/1001 -i - \
  -vf "format=gbrp16le,zscale=pin=bt709:tin=iec61966-2-1:min=gbr:rin=full:p=bt709:t=bt709:m=bt709:r=limited:dither=ordered,format=$format" \
  "${encoder[@]}" -color_range tv -colorspace bt709 -color_trc bt709 -color_primaries bt709 -preset fast -crf 16 -movflags +faststart "$out"
