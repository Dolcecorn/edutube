"""Genera la misma frase con varias configuraciones de Chatterbox para comparar acentos."""
import sys, json
from pathlib import Path
import torch, torchaudio
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

ref, texto, salida = sys.argv[1], sys.argv[2], Path(sys.argv[3])
variantes = json.loads(sys.argv[4])
salida.mkdir(parents=True, exist_ok=True)
orig = torch.load
torch.load = lambda *a, **k: orig(*a, **{**k, "map_location": torch.device("cpu")})
m = ChatterboxMultilingualTTS.from_pretrained(device=torch.device("cpu"))
torch.load = orig
for nombre, aj in variantes.items():
    torch.manual_seed(1000)
    wav = m.generate(texto, language_id="es", audio_prompt_path=ref, **aj)
    torchaudio.save(str(salida / f"{nombre}.wav"), wav, m.sr)
    print(nombre, aj, flush=True)
