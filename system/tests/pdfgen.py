"""A small writer of PDF files with real text. A page is a list of lines."""
def PDF(name,pages,w=500,h=400):
    q=lambda t: t.replace("\\","\\\\").replace("(","\\(").replace(")","\\)"); O=[b"<</Type/Catalog/Pages 2 0 R>>",b"",b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"]; K=[]
    for p in pages:
        c=("BT /F 12 Tf 22 TL 30 %d Td "%(h-50)+" ".join("(%s) Tj T*"%q(l) for l in p)+" ET").encode("cp1252"); O.append(b"<</Length %d>>stream\n"%len(c)+c+b"\nendstream"); O.append(b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 %d %d]/Resources<</Font<</F 3 0 R>>>>/Contents %d 0 R>>"%(w,h,len(O))); K.append(len(O))
    O[1]=b"<</Type/Pages/Count %d/Kids[%s]>>"%(len(K),b" ".join(b"%d 0 R"%k for k in K)); X=[]; out=[b"%PDF-1.4\n"]; n=9
    for i,o in enumerate(O,1): X.append(n); y=b"%d 0 obj\n"%i+o+b"\nendobj\n"; out.append(y); n+=len(y)
    out.append(b"xref\n0 %d\n0000000000 65535 f \n"%(len(O)+1)+b"".join(b"%010d 00000 n \n"%x for x in X)+b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF"%(len(O)+1,n)); open(name,"wb").write(b"".join(out))
