import json
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter
import numpy as np
import sys

from handheld_matte import refine_finger_matte

root = Path(__file__).resolve().parent.parent
if len(sys.argv) != 2:
    raise SystemExit('Usage: python source/build-handheld.py reference.jpg')
with Image.open(sys.argv[1]) as im:
    photo = im.convert('RGB')
if photo.size != (1440, 1920):
    raise ValueError('Expected the 1440 × 1920 calibrated reference')

def outline(start, segments):
    mask = Image.new('L', (4320, 5760))
    point = np.array(start)
    points = [point]
    for segment in segments:
        if len(segment) == 2:
            point = np.array(segment)
            points.append(point)
        else:
            a, b, end = np.array(segment).reshape(3, 2)
            t = np.linspace(0, 1, 45)[1:, None]
            points.extend((1-t)**3*point + 3*t*(1-t)**2*a + 3*t*t*(1-t)*b + t**3*end)
            point = end
    ImageDraw.Draw(mask).polygon([tuple(q*3) for q in points], fill=255)
    return mask.resize(photo.size, Image.Resampling.LANCZOS)

# Outer skin contour, continuing across the portion behind the device.
hand = outline((879,553), [
    (896,521,913,506,924,514),(948,534,956,556,976,574),
    (1043,639,1151,739,1230,783),(1305,825,1345,855,1351,929),
    (1356,1014,1410,1091,1440,1158),(1440,1656),
    (1392,1702,1349,1725,1283,1699),(1192,1674,1167,1641,1139,1631),
    (997,1617,923,1568,818,1531),(713,1475,627,1443,511,1387),
    (477,1358,420,1340,410,1294),(404,1262,364,1240,376,1215),
    (383,1192,407,1181,432,1179),(401,1151,332,1122,321,1080),
    (305,1050,306,1043,316,1037),(294,1014,289,992,306,972),
    (319,953,343,942,370,950),(370,931),
    (329,904,278,873,244,850),(209,825,189,787,215,754),
    (233,727,261,715,295,723),(319,729),(879,553)
])
# Resolve the outer thumb edge against the actual backdrop pixels instead
# of keeping the provisional spline that clips its tip and outer curve.
reference = np.asarray(photo)
original_alpha = np.asarray(hand)
edge_alpha = original_alpha.copy()
edge_rgb = reference.copy()
for y in range(504, 866):
    existing = np.flatnonzero(original_alpha[y] > 127)
    if existing.size:
        right = existing[-1]
    else:
        right = 924
    left = max(right-20, round(.314*y+712))
    stop = min(right+24, 1410)
    if left >= stop:
        continue
    region = reference[y,left:stop].astype(float)
    backdrop = np.median(reference[y,stop+5:stop+24].astype(float), axis=0)
    depth = backdrop[2] - region[:,2]
    skin_tone = (region[:,0]-region[:,2]) - (backdrop[0]-backdrop[2])
    evidence = np.maximum(depth, skin_tone)
    coverage = np.clip((evidence-2)/11, 0, 1)
    # A short horizontal transition avoids a hard seam with the interior.
    distance = np.arange(left,stop) - right
    weight = np.clip((distance+20)/8,0,1)
    blended = original_alpha[y,left:stop]*(1-weight) + 255*coverage*weight
    edge_alpha[y,left:stop] = np.rint(blended).astype(np.uint8)
    mixed = (coverage > .10) & (coverage < .95) & (weight > .95)
    unmixed = (region[mixed] - (1-coverage[mixed,None])*backdrop)/coverage[mixed,None]
    edge_rgb[y,left:stop][mixed] = np.rint(unmixed.clip(0,255)).astype(np.uint8)
changed = edge_alpha != original_alpha
filtered = np.asarray(Image.fromarray(edge_alpha).filter(ImageFilter.MedianFilter(3)))
edge_alpha[changed] = filtered[changed]
hand = Image.fromarray(edge_alpha)
# The studio background remains visible through the thumb–palm gap.
gap = outline((936,748), [
    (958,787,1003,825,1054,853),(1080,866,1081,873,1087,892),
    (1088,897,1090,902,1093,906),(1072,909,1034,897,1005,878),
    (985,863,966,848,951,820),(936,748)
])
hand = ImageChops.subtract(hand, gap)
# Exclusion matte for the photographed phone, including the metal rails.
phone = outline((171,236), [
    (181,195,232,174,266,174),(627,109),(696,97,743,125,765,183),
    (1100,1241),(1132,1312,1121,1372,1058,1391),(661,1480),
    (600,1503,547,1489,524,1438),(174,323),(166,295,160,254,171,236)
])
rgb = edge_rgb.copy()
alpha = np.asarray(hand).copy()
# Suppress gray backdrop spill only along the soft lower skin contours.
inner = np.asarray(hand.filter(ImageFilter.MinFilter(7)), dtype=float)
edge_weight = (alpha.astype(float)-inner)/255
brightness = np.clip((rgb[:,:,2].astype(float)-95)/75,0,1)
yy = np.arange(photo.height)[:,None]
trim = edge_weight*brightness*(yy >= 740)
alpha = np.rint(alpha*(1-.58*trim)).astype(np.uint8)
# The pictured phone hides this area. Keep it transparent so the hand
# layer stores visible skin only, without striped extrapolated fill.
alpha = np.asarray(ImageChops.subtract(Image.fromarray(alpha), phone)).copy()
# The left fingertips are rendered exclusively by the foreground asset.
yy, xx = np.ogrid[:photo.height, :photo.width]
alpha[(yy >= 700) & (yy < 1400) & (xx < .31*yy + 150)] = 0
rgb[alpha == 0] = 0
out = Image.fromarray(np.dstack((rgb, alpha)))
# Crop the hand at the same right edge used by the published composition.
# Preserve its original left/top registration with the phone and fingertips.
config = json.loads((root/'scenes.json').read_text(encoding='utf-8-sig'))
view = config['views']['handheld']
canvas_width = config['canvas'][0]
right = round(photo.width*(canvas_width-view['horizontalOffset'])/canvas_width)
out.crop((0,0,right,photo.height)).save(root/view['handUnderlay'], optimize=True)

# Trace the three individually visible fingertips, including the curves
# that cross the left rail. These are photographed skin pixels.
fingers = (
    outline((303,731), [
        (286,714,255,717,231,737),(209,755,200,777,205,796),
        (213,833,230,849,260,864),(306,890,344,910,366,930),
        (361,911,355,893,352,875),(342,847,347,828,338,804),
        (330,783,318,751,303,731)
    ]),
    outline((370,949), [
        (345,944,328,955,311,973),(293,992,289,1015,308,1037),
        (318,1049,313,1050,317,1065),(320,1095,338,1118,366,1137),
        (388,1154,421,1176,450,1194),(440,1162,432,1135,432,1118),
        (429,1104,413,1095,414,1063),(414,1043,417,1030,411,1012),
        (403,984,390,960,370,949)
    ]),
    outline((410,1185), [
        (392,1192,374,1200,374,1220),(372,1235,382,1249,394,1264),
        (402,1276,405,1292,411,1309),(419,1332,436,1342,463,1358),
        (479,1368,500,1381,511,1390),(506,1366,493,1332,491,1314),
        (487,1293,482,1270,479,1252),(471,1224,451,1203,436,1192),
        (429,1187,420,1183,410,1185)
    ]),
)
thumb = outline((881,552), [
    (895,532,908,514,921,514),
    (940,525,954,554,977,576),
    (1035,628,1103,697,1157,735),
    (1170,769,1134,802,1090,862),
    (1062,859,1038,846,1019,827),
    (982,793,950,776,936,746),
    (919,695,900,633,881,552)
])
# Retain only the visible thumb skin and its continuous connection to the palm.
thumb = ImageChops.darker(thumb,hand.filter(ImageFilter.MinFilter(5)))
thumb = thumb.filter(ImageFilter.MinFilter(3))
pixel = np.asarray(photo)
matte = ImageChops.lighter(ImageChops.lighter(*fingers[:2]), fingers[2])
# Refine the hand-to-gray transition using the neighboring background
# sampled at the same height. Keep the hand-to-metal boundary geometric.
band = np.asarray(matte.filter(ImageFilter.MaxFilter(17))) > 0
a = np.asarray(matte).copy()
for y in np.flatnonzero(band.any(axis=1)):
    xs = np.flatnonzero(band[y])
    left = xs[0]
    section = xs[xs < left + 24]
    gray = float(np.median(pixel[y, max(0,left-25):left-3, 0]))
    signal = gray - pixel[y, section, 0].astype(float)
    a[y,section] = np.rint(255*np.clip((signal-4)/26,0,1)).astype(np.uint8)

# Remove pale background/rail pixels left in the subpixel edge band.
neutral = (pixel.max(axis=2).astype(float)-pixel.min(axis=2)) < 12
pale = np.clip((177-pixel[:,:,0].astype(float))/24,0,1)
a[neutral] = np.rint(a[neutral]*pale[neutral]).astype(np.uint8)
a = np.maximum(a, np.asarray(thumb))
fg_rgb = pixel.copy()
fg_rgb[a == 0] = 0
overlay = Image.fromarray(np.dstack((fg_rgb, a)))
refine_finger_matte(overlay).save(root/view['handOverlay'], optimize=True)
