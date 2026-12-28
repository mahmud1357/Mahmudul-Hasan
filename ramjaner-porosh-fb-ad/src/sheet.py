"""Contact sheet of preview stills: sheet.py OUT t1 t2 ..."""
import sys
from PIL import Image
from lib import WORK
out, ts = sys.argv[1], sys.argv[2:]
ims = [Image.open(f'{WORK}/preview/t{float(t):06.2f}.png').resize((432, 540)) for t in ts]
s = Image.new('RGB', (432 * 4, 540 * ((len(ims) + 3) // 4)))
for i, im in enumerate(ims):
    s.paste(im, ((i % 4) * 432, (i // 4) * 540))
s.save(out, quality=88)
