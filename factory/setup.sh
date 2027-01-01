#!/bin/bash
# Rebuild Kamay's Mac layout (~/Kamay) on a GitHub server, so the clip pipeline
# runs here UNCHANGED - every script finds its tools and files where it expects.
# 19 Sept 2026: the cloud clip factory, so clips get made with the Mac shut.
set -euo pipefail
K="$HOME/Kamay"
mkdir -p "$K/bin" "$K/Kamay Content/1_RAW/KT_SOURCE" "$K/POST_TODAY" "$K/work/proposals" \
         "$K/transcripts" "$K/logs" "$K/whisper.cpp/build/bin" "$K/whisper.cpp/models"

# THE THREE RELEASES THE FACTORY STORES INTO (2 Oct 2026). kt-machine made them by
# hand long ago; a brand-new copy has none, so on the first member run every
# upload failed quietly and 14 minutes of downloads were thrown away. sources =
# encrypted episodes + transcripts, media = finished clips, state = posted log.
# Already there = nothing happens.
if [ -n "${GH_TOKEN:-}" ] && [ -n "${GITHUB_REPOSITORY:-}" ]; then
  for tag in sources media state; do
    gh release view "$tag" -R "$GITHUB_REPOSITORY" >/dev/null 2>&1 || \
      gh release create "$tag" -R "$GITHUB_REPOSITORY" --title "$tag" \
        --notes "Storage for the factory. Do not delete." >/dev/null && echo "release $tag ready"
  done
fi
sudo apt-get -qq update >/dev/null
sudo apt-get -qq install -y ffmpeg fonts-liberation cmake >/dev/null
pip install -q opencv-python-headless numpy pillow requests   # requests: add_clips.true_caption imports engine/poster (2 Nov 2026: the 04:45 UTC run lost 4 clips)

ln -sf /usr/bin/ffmpeg  "$K/bin/ffmpeg"
ln -sf /usr/bin/ffprobe "$K/bin/ffprobe"
ln -sf "$(command -v gh)" "$K/bin/gh"
cp factory/assets/mont_black.ttf factory/assets/yunet.onnx "$K/bin/"
cp factory/assets/cinema_*.ttf factory/assets/proven_*.ttf "$K/bin/" 2>/dev/null || true   # the cinema look (kt_render, 1 Nov 2026)
# WHERE CLIPS ARE BUILT, two more tools (kit 1.11.0, 30 Dec 2026; found by Yaren's factory). Here and not in the workflow file,
# so every member's factory gets them without anybody at a computer.
# 1. IT MUST BE KEVIN: a guest's own story was posted as "Kevin Trudeau says". His voice and face references ship with the kit,
#    the two models come from the kit's own "models" release and are checked by fingerprint. Without them no clip is built.
# 2. EXACT CAPTIONS (kt_align): it was never installed in members' factories, so words ran up to 1 s late. No aligner = no
#    clip is built, and the next run tries again.
cp factory/assets/kevin_face_refs.npy factory/assets/kevin_voice_ref.npy "$K/bin/"
if [ "${GITHUB_JOB:-}" = build ] || [ "${KEVIN_TOOLS:-}" = 1 ]; then
  KIT="$(python3 -c "import json;print(json.load(open('KIT.json')).get('upstream') or 'kamaycampos/affiliate-factory')")"
  for m in "sface.onnx 0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79" "kevin_spk.onnx 00eddc01af58afef93d870df1138e41711619b4b7c1c505b48106ee003daa833"; do
    set -- $m
    curl -sfL --retry 5 --retry-delay 5 --max-time 180 -o "$K/bin/$1" "https://github.com/$KIT/releases/download/models/$1" || true
    echo "$2  $K/bin/$1" | sha256sum -c --quiet || { echo "KEVIN CHECK: $1 did not arrive whole - nothing is built, the next run tries again"; exit 1; }
  done
  pip install -q sherpa-onnx
  # no exact timing, no clip (31 Dec 2026): three tries, then this build stops and the plan waits for the next run
  for n in 1 2 3; do
    timeout 600 pip install -q torch==2.8.0 torchaudio==2.8.0 soundfile --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple \
      && timeout 300 python3 -c "import torchaudio; torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H.get_model()" 2>/dev/null \
      && { echo "setup: caption aligner ready"; ALIGNER=1; break; }
    sleep 20
  done
  [ "${ALIGNER:-}" = 1 ] || { echo "setup: caption aligner could not be installed - nothing is built on guessed times"; exit 1; }
fi
# Liberation Sans is metrically identical to Arial and free to ship; Apple's
# Arial file is not ours to publish in a public repository.
ln -sf /usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf "$K/bin/arial_bold.ttf"
# THE SHARED ENGINE FIRST, then this project's own files. One canonical copy of the
# parts no brand owns (word timings, caption breaks, caption timing anchored to the
# sound, face framing, the read-back check) lives in shared/ and every factory pulls
# it, so an improvement made for one project is live in all of them on the next run.
# Kamay, 27 Sept 2026: "make it automatic, at all times, and vice versa."
cp shared/*.py "$K/"
cp factory/pipeline/*.py "$K/"
python3 - <<'EOF'
import hashlib, json, os
d = "shared"
man = json.load(open(os.path.join(d, "MANIFEST.json")))["files"]
bad = [f for f, h in man.items()
       if hashlib.sha1(open(os.path.join(d, f), "rb").read()).hexdigest() != h]
if bad:
    raise SystemExit(f"shared engine drifted, MANIFEST does not match: {bad}")
print(f"shared engine ok, {len(man)} modules")
EOF
cp factory/kt_series.json "$K/kt_series.json"
# A MEMBER'S OWN STYLE (Affiliate Factory, 2 Oct 2026). Only a member's copy has
# my_brand/style.json; without it the renderer keeps every house default.
if [ -f my_brand/style.json ]; then cp my_brand/style.json "$K/style.json"; fi
ln -sfn "$GITHUB_WORKSPACE" "$K/kt-machine"

# whisper.cpp pinned to the exact commit the Mac runs, so word timings match.
W="$HOME/wcache"
if [ ! -x "$W/whisper-cli" ]; then
  mkdir -p "$W"
  git clone -q https://github.com/ggml-org/whisper.cpp /tmp/whisper.cpp
  git -C /tmp/whisper.cpp checkout -q 2ca53bb45e38748d07b310eeb36245a7157ac882
  # BUILD IT PORTABLE, NOT FAST. The binary is built once and CACHED, and GitHub hands
  # out runners with different CPUs - so a build tuned to the machine that made it dies
  # with SIGILL on the next machine that restores it. Seven of ten shards died that way
  # in a sister repository while three succeeded in the same run. Here it would be
  # quieter and worse: the word pass returns nothing, the renderer falls back to the old
  # caption path, and the clips come out with cruder timing and nobody notices.
  cmake -S /tmp/whisper.cpp -B /tmp/whisper.cpp/build -DCMAKE_BUILD_TYPE=Release \
        -DGGML_NATIVE=OFF -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF >/dev/null
  cmake --build /tmp/whisper.cpp/build -j"$(nproc)" --config Release --target whisper-cli >/dev/null
  cp /tmp/whisper.cpp/build/bin/whisper-cli "$W/"
fi
[ -s "$W/ggml-small.en.bin" ] || curl -sL -o "$W/ggml-small.en.bin" \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en.bin
ln -sf "$W/whisper-cli" "$K/whisper.cpp/build/bin/whisper-cli"
ln -sf "$W/ggml-small.en.bin" "$K/whisper.cpp/models/ggml-small.en.bin"
"$K/whisper.cpp/build/bin/whisper-cli" --help >/dev/null 2>&1 && echo "setup ok: whisper, ffmpeg, fonts, pipeline"
