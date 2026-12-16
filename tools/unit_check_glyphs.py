# Run inside Glyphs: compare the open font with the snapshot shape by shape.
# A layer is consistent when every shape moved by the same horizontal amount and nothing moved vertically.
def unit_check(font, snap, U=10):
    def shape_x(l):
        out=[]
        for s in l.shapes:
            b=s.bounds
            out.append((round(b.origin.x,2),round(b.origin.y,2),round(b.size.width,2),round(b.size.height,2)) if b.size.width>0 or b.size.height>0 else None)
        return out
    split=[]; off=[]; shifts={}
    for g in font.glyphs:
        sg=snap.glyphs[g.name]
        for m in font.masters:
            l=g.layers[m.id]; s=sg.layers[m.id]
            if g.export and l.width % U: off.append((g.name,m.name[:3],l.width))
            a,b=shape_x(l),shape_x(s)
            if len(a)!=len(b): split.append((g.name,m.name[:3],'shape count')); continue
            ds=set()
            for x,y in zip(a,b):
                if x is None or y is None: continue
                if abs(x[1]-y[1])>0.01 or abs(x[2]-y[2])>0.01 or abs(x[3]-y[3])>0.01: ds.add('shape')
                else: ds.add(round(x[0]-y[0],2))
            an=[round(p.position.x-q.position.x,2) for p,q in zip(l.anchors,s.anchors)]
            if len(ds)>1 or 'shape' in ds: split.append((g.name,m.name[:3],sorted(ds,key=str)))
            shifts[(g.name,m.id)]=(next(iter(ds)) if len(ds)==1 else None, l.width-s.width, an)
    return off, split, shifts
