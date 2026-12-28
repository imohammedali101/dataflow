"""The model files: where they come from, and their checksums. Runs in a container that holds no documents.
get = download what is missing (only from Hugging Face and GitHub), check = compare every file with its checksum."""
import hashlib, os, shutil, subprocess, sys, urllib.request
D='/models'; HF='https://huggingface.co/{}/resolve/{}/{}'
E5=('intfloat/multilingual-e5-small','614241f622f53c4eeff9890bdc4f31cfecc418b3'); BE=('Snifts/indictrans2-indic-en-dist-200M-ct2-int8','2c6c48eb962cef82888462747bcd002c97b258bb'); EB=('zaidwhys/indictrans2-en-indic-dist-200M-ct2-int8','abf8512c45febe9cc9fbb30ee781bb3be4f18956')
T='https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/e12c65a915945e4c28e237a9b52bc4a8f39a0cec/{}.traineddata'
F={'e5-small/sentencepiece.bpe.model':(HF.format(*E5,'onnx/sentencepiece.bpe.model'),'cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865'),
 'indic-bn-en/model.bin':(HF.format(*BE,'model.bin'),'1fc7e1b686711325b8a941b8a375fdea574216b113c707eb548a762b9fb521d2'),
 'indic-bn-en/model.SRC':(HF.format(*BE,'model.SRC'),'ac9257c8e76b8b607705b959cc3d075656ea33032f7a974e467b8941df6e98d4'),
 'indic-bn-en/config.json':(HF.format(*BE,'config.json'),'531f7f8d8bf8b73a1580b73c04b58bf134ac490284f4f7af6c20ad238499ae37'),
 'indic-bn-en/source_vocabulary.txt':(HF.format(*BE,'source_vocabulary.txt'),'e9f939a7c8c2bcf4d10ad8b992a26d557d0389a763c09b707bed479f9b50fde0'),
 'indic-bn-en/target_vocabulary.txt':(HF.format(*BE,'target_vocabulary.txt'),'b4087be777a19b028de20d4c1d428e52a79bf4fcf1fa4bf9481f1d0a7cccfe9d'),
 'indic-bn-en/LICENSE':(HF.format(*BE,'LICENSE'),'383258420065a19d9fef0daf00d10792d3f8a5ccf783d94a91f5d6755386615b'),
 'indic-en-bn/model.bin':(HF.format(*EB,'model.bin'),'c2cbf665f6a11655291641f6cf4bf047bd86bdec0c7ea368f948bc8a01b27c8d'),
 'indic-en-bn/model.SRC':(HF.format(*EB,'model.SRC'),'3cedc5cbcc740369b76201942a0f096fec7287fee039b55bdb956f301235b914'),
 'indic-en-bn/config.json':(HF.format(*EB,'config.json'),'fd782624788113fe180ddc1b8973919be65a77aa5654ef6edf96b6910b20b1a9'),
 'indic-en-bn/source_vocabulary.json':(HF.format(*EB,'source_vocabulary.json'),'db69a05542e4af09355a524cd9dd421b5276d99a00e6cb29f0ff330dd4c2c9b6'),
 'indic-en-bn/target_vocabulary.json':(HF.format(*EB,'target_vocabulary.json'),'2f0150b3d759c0fd58cbbcf17ee7caf34d3f19e59fc0ec5d7d7fb7508eddfa0b'),
 'indic-en-bn/LICENSE':(HF.format(*EB,'LICENSE'),'383258420065a19d9fef0daf00d10792d3f8a5ccf783d94a91f5d6755386615b'),
 'tessbest/ben.traineddata':(T.format('ben'),'1cd0129288d1f74f6661c35e638e487bd146a66bb732ecd9e011e48dcb0df623'),
 'tessbest/eng.traineddata':(T.format('eng'),'8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba')}
FULL=(HF.format(*E5,'onnx/model.onnx'),'ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665'); SMALL=('e5-small/model_int8.onnx','99ca5eebc0d6036f90c550b0b2db8021ba7ded20848027081f4e45e7ac2f0a58')
def sha(p):
    h=hashlib.sha256()
    try:
        with open(p,'rb') as f:
            while b:=f.read(1<<20): h.update(b)
    except OSError: return None
    return h.hexdigest()
def fetch(url,p,want):
    os.makedirs(os.path.dirname(p),exist_ok=True); t=p+'.part'
    for i in range(6): # an interrupted download goes on where it stopped
        try:
            a=os.path.getsize(t) if os.path.exists(t) else 0; r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'kg-setup',**({'Range':f'bytes={a}-'} if a else {})}),timeout=60)
            with open(t,'ab' if r.status==206 else 'wb') as o: shutil.copyfileobj(r,o,1<<20)
        except OSError as e:
            if getattr(e,'code',0)!=416: print('   again:',e,flush=True); continue
        if sha(t)==want: os.replace(t,p); return
        os.remove(t)
    raise SystemExit(f'{p}: could not be downloaded, or its checksum is wrong. Nothing was changed.')
def shrink():
    """The question model is made smaller here, from the original, with the maker's own tool."""
    full='/tmp/model.onnx'; print('  model.onnx (470 MB)',flush=True); fetch(FULL[0],full,FULL[1])
    subprocess.run([sys.executable,'-m','pip','install','-q','--root-user-action=ignore','--target','/tmp/x','--no-deps','onnx==1.24.0','sympy==1.14.0','mpmath==1.3.0','protobuf==6.33.0','ml_dtypes==0.5.4','typing_extensions==4.15.0'],check=True); sys.path.insert(0,'/tmp/x')
    from onnxruntime.quantization import quantize_dynamic,QuantType
    t=f'{D}/{SMALL[0]}.part'; os.makedirs(os.path.dirname(t),exist_ok=True); quantize_dynamic(full,t,weight_type=QuantType.QInt8,per_channel=True,reduce_range=True); os.remove(full)
    if sha(t)!=SMALL[1]: raise SystemExit('the smaller model differs from the tested one. Nothing was changed.')
    os.replace(t,f'{D}/{SMALL[0]}')
def main(cmd):
    bad=[]
    for p,(url,h) in F.items():
        if sha(f'{D}/{p}')==h: continue
        if cmd=='get': print(' ',p,flush=True); fetch(url,f'{D}/{p}',h)
        else: bad.append(p)
    if sha(f'{D}/{SMALL[0]}')!=SMALL[1]:
        if cmd=='get': shrink()
        else: bad.append(SMALL[0])
    if cmd=='get':
        for d,_,f in os.walk(D): os.chmod(d,0o755); [os.chmod(f'{d}/{x}',0o644) for x in f]
    print('damaged or missing: '+', '.join(bad) if bad else f'{len(F)+1} model files are complete and unchanged'); return bool(bad)
if __name__=='__main__': sys.exit(main(sys.argv[1]))
