"""Display-only filters for 8-bit limited-range preview frames."""
MODES = ('zebra', 'peaking', 'false-color')

# Inclusive upper luma code and limited-range YUV colour. Gaps retain grey detail.
BANDS = [(15, (65, 202, 190)), (26, (41, 240, 110)), (103, ('val', 128, 128)),
         (114, (145, 54, 34)), (158, ('val', 128, 128)), (169, (161, 143, 185)),
         (212, ('val', 128, 128)), (234, (210, 16, 146)), (255, (81, 90, 240))]


def palette():
    def channel(i):
        expr = str(BANDS[-1][1][i])
        for limit, color in reversed(BANDS[:-1]):
            expr = f'if(lte(val,{limit}),{color[i]},{expr})'
        return f"c{i}='{expr}'"
    return 'format=yuv444p,pseudocolor=' + ':'.join(map(channel, range(3))) + ',format=yuv420p'


def effect(mode, threshold):
    if mode == 'zebra':
        return ("geq=lum='if(gt(lum(X,Y),210)*lt(mod(X+Y,12),6),16,lum(X,Y))'"
                ":cb='cb(X,Y)':cr='cr(X,Y)'")
    if mode == 'false-color':
        return palette()
    if mode != 'peaking' or type(threshold) is not int or not 1 <= threshold <= 255:
        raise ValueError('Expected a monitor mode and a peaking threshold of 1–255')
    return ("format=yuv444p,split=3[base][ink][edges];"
            "[ink]lutyuv=y=145:u=54:v=34[green];"
            f"[edges]sobel=planes=1,lutyuv=y='if(gte(val,{threshold}),255,0)',"
            "pseudocolor=c0=val:c1=val:c2=val[mask];"
            "[base][green][mask]maskedmerge,format=yuv420p")


def graph(mode, threshold, waveform):
    split = 'split=3[clean][screen][scope]' if waveform else 'split[clean][screen]'
    end = ('[marked];[scope]waveform=mode=column:display=overlay:components=1,'
           'scale=256:104[wave];[marked][wave]overlay=12:244[monitor]' if waveform else '[monitor]')
    return (f'[0:v]format=yuv420p,{split};[screen]{effect(mode, threshold)},'
            'drawbox=x=0:y=46:w=640:h=268:color=white:t=2' + end)
