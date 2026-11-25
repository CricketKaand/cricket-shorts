import json, soundfile as sf, numpy as np
from kokoro import KPipeline
p = KPipeline(lang_code='h')
for i, t in enumerate(json.load(open('lines.json'))):
    aud = np.concatenate([a.numpy() if hasattr(a,'numpy') else a for _,_,a in p(t, voice='hm_omega', speed=1.08)])
    sf.write(f'/tmp/v3/k{i}.wav', aud, 24000)
print('ok')
