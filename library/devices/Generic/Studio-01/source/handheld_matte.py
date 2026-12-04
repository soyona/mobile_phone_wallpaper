"""Refine the three left finger mattes used by the Studio-01 grip."""
import numpy as np
from PIL import Image, ImageDraw


FINGER_CONTOURS = (
    ((320,739), (
        (297,712,263,712,236,733), (210,752,202,776,206,796),
        (211,830,233,849,265,868), (305,890,340,920,376,935),
        (375,874,351,767,320,739),
    )),
    ((384,950), (
        (363,939,337,945,315,965), (294,984,288,1008,300,1032),
        (308,1048,313,1056,317,1076), (326,1113,349,1130,382,1153),
        (410,1173,439,1191,463,1200), (458,1159,437,1126,432,1089),
        (425,1050,424,973,384,950),
    )),
    ((452,1192), (
        (431,1177,408,1182,389,1196), (368,1210,371,1238,386,1256),
        (398,1271,400,1292,412,1316), (427,1342,454,1355,478,1371),
        (493,1383,512,1395,528,1400), (519,1369,508,1330,503,1292),
        (499,1256,482,1211,452,1192),
    )),
)


def refine_finger_matte(overlay):
    """Round the exposed fingertips, removing reference-phone highlights."""
    box = (192, 708, 550, 1406)
    original = np.asarray(overlay.crop(box))
    rgb = original[:,:,:3]
    old_alpha = original[:,:,3]
    height, width = old_alpha.shape
    origin = np.array(box[:2])
    t = np.linspace(0,1,50)[:,None]
    red,_,blue = rgb.astype(np.int16).transpose(2,0,1)
    # Keep the reference skin's light gradient and fine texture. Reject the
    # neutral, bright slivers left by the photographed phone and background.
    skin = (old_alpha>=220)&((red-blue>=12)|(blue<75))
    repaired = Image.new('RGBA',(width,height))
    reference_rows = ((718,930),(948,1184),(1188,1389))
    for (start, curves), (top,bottom) in zip(FINGER_CONTOURS,reference_rows):
        matte = Image.new('L',(width*3,height*3))
        draw = ImageDraw.Draw(matte)
        point = np.array(start)
        points = [point]
        for curve in curves:
            a,b,end = np.array(curve).reshape(3,2)
            points.extend((1-t)**3*point + 3*(1-t)**2*t*a + 3*(1-t)*t**2*b + t**3*end)
            point = end
        draw.polygon([tuple((p-origin)*3) for p in points],fill=255)
        alpha = np.asarray(matte.resize((width,height),Image.Resampling.LANCZOS))
        clean = np.zeros_like(rgb)
        old_rows = np.flatnonzero(np.count_nonzero(skin[top-box[1]:bottom-box[1]],axis=1)>5)+top-box[1]
        new_rows = np.flatnonzero(np.count_nonzero(alpha>=128,axis=1)>0)
        for y in np.flatnonzero(np.any(alpha>0,axis=1)):
            corresponding = np.interp(y,[new_rows[0],new_rows[-1]],[old_rows[0],old_rows[-1]])
            target_x = np.flatnonzero(alpha[y]>0)
            inner_x = np.flatnonzero(alpha[y]>=128)
            if not inner_x.size:
                inner_x = target_x
            position = np.interp(target_x,[inner_x[0],max(inner_x[-1],inner_x[0]+1)],[0,1])
            next_row = min(np.searchsorted(old_rows,corresponding),old_rows.size-1)
            y0,y1 = old_rows[max(0,next_row-1)],old_rows[next_row]
            weight = (corresponding-y0)/max(1,y1-y0)
            samples = []
            for source_y in (y0,y1):
                source_x = np.flatnonzero(skin[source_y])
                sample_x = source_x[0]+position*(source_x[-1]-source_x[0])
                samples.append(np.column_stack([
                    np.interp(sample_x,source_x,rgb[source_y,source_x,channel])
                    for channel in range(3)
                ]))
            clean[y,target_x] = np.rint(samples[0]*(1-weight)+samples[1]*weight).astype(np.uint8)
        repaired.alpha_composite(Image.fromarray(np.dstack((clean,alpha))))
    result = overlay.copy()
    result.paste(repaired,box[:2])
    return result
