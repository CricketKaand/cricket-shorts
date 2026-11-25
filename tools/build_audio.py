# build_audio.py <voice_prefix> <ext>  e.g. /tmp/cb_l wav
# Trims each line, places them on a timeline, writes /tmp/v3/voice.wav + timing.json
import sys, subprocess, json, os
os.makedirs('/tmp/v3', exist_ok=True)
pre, ext = sys.argv[1], sys.argv[2]
tempo = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
GAP = 0.28; START = 0.05; OUTRO = 1.8
files = []
for i in range(7):
    out = f'/tmp/v3/line{i}.wav'
    af = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02,"
          "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse")
    if tempo != 1.0: af += f",atempo={tempo}"
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{pre}{i}.{ext}', '-af', af,
                    '-ar', '48000', '-ac', '1', out], check=True)
    files.append(out)
durs = [float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                       '-of', 'csv=p=0', f])) for f in files]
starts = []; t = START
for d in durs: starts.append(t); t += d + GAP
total = t - GAP + OUTRO
# place with adelay
inputs = []; flt = []
for i, f in enumerate(files):
    inputs += ['-i', f]; ms = int(starts[i] * 1000)
    flt.append(f'[{i}:a]adelay={ms}|{ms}[a{i}]')
flt.append(''.join(f'[a{i}]' for i in range(7)) + f'amix=inputs=7:normalize=0,apad,atrim=0:{total}[out]')
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *inputs, '-filter_complex', ';'.join(flt),
                '-map', '[out]', '-ar', '48000', '-ac', '1', '/tmp/v3/voice.wav'], check=True)
json.dump({'starts': starts, 'durs': durs, 'total': total}, open('/tmp/v3/timing.json', 'w'))
print('durs', [round(d, 2) for d in durs], 'total', round(total, 2))
