"""T5 picture-only charts: can a small local model read the values? Values are known; some charts print them, some do not."""
import sys,json,base64,time,re,requests,os,io
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
URL,OUT=sys.argv[1:3]; D='/store/charts'; os.makedirs(D,exist_ok=True); plt.rcParams['font.family']=['Noto Sans Bengali','Noto Sans']
Q=[('bar_labels',1,'bar',['Dhaka','Khulna','Sylhet'],{'2025':[120,85,60],'2026':[135,90,72]}),('bar_nolabels',0,'bar',['Dhaka','Khulna','Sylhet'],{'2025':[120,85,60],'2026':[135,90,72]}),('line_labels',1,'line',['Jan','Feb','Mar','Apr','May'],{'Output':[14.2,15.8,13.1,17.6,19.4]}),('line_nolabels',0,'line',['Jan','Feb','Mar','Apr','May'],{'Output':[14.2,15.8,13.1,17.6,19.4]}),('pie_labels',1,'pie',['Cotton','Jute','Silk'],{'share':[55,30,15]}),('bar_bangla_labels',1,'bar',['ঢাকা','খুলনা','সিলেট'],{'বাজেট':[450,320,275]})]
def draw(n,lab,kind,cats,S):
    f,a=plt.subplots(figsize=(5,3.4),dpi=110)
    if kind=='pie': a.pie(S['share'],labels=cats,autopct='%d%%' if lab else None)
    else:
        for i,(k,v) in enumerate(S.items()):
            if kind=='bar': w=.8/len(S); b=a.bar([x+i*w for x in range(len(cats))],v,w,label=k); lab and a.bar_label(b)
            else: a.plot(range(len(cats)),v,marker='o',label=k); lab and [a.annotate(str(y),(x,y),textcoords='offset points',xytext=(0,6)) for x,y in enumerate(v)]
        a.set_xticks([x+.4*(len(S)-1)/len(S) for x in range(len(cats))],cats); a.legend()
    a.set_title(n.split('_')[0]+' chart'); f.tight_layout(); p=f'{D}/{n}.png'; f.savefig(p); plt.close(f); return p
R=[]
for n,lab,kind,cats,S in Q:
    b=base64.b64encode(open(draw(n,lab,kind,cats,S),'rb').read()).decode(); t=time.time()
    try: r=requests.post(URL+'/v1/chat/completions',json=dict(temperature=0,max_tokens=350,messages=[dict(role='user',content=[dict(type='image_url',image_url=dict(url='data:image/png;base64,'+b)),dict(type='text',text='Convert chart to table.')])]),timeout=100).json(); out=r['choices'][0]['message']['content']
    except Exception as e: out='ERROR '+repr(e)[:150]
    s=time.time()-t; nums=[float(x.replace(',','')) for x in re.findall(r'(?<![\w.])\d[\d,]*\.?\d*',re.sub(r'<loc_\d+>','',out)) if x.replace(',','').replace('.','',1).isdigit()]; want=[v for x in S.values() for v in x]
    ex=sum(any(abs(v-y)<1e-6 for y in nums) for v in want); near=sum(any(abs(v-y)<=.05*v for y in nums) for v in want); R.append(dict(chart=n,values_printed=bool(lab),values=len(want),exact=ex,within_5pct=near,categories_found=sum(c in out for c in cats),categories=len(cats),seconds=round(s,1),output=out[:500])); print({k:v for k,v in R[-1].items() if k!='output'},'|',out[:160].replace('\n',' '),flush=True)
json.dump(R,open(OUT,'w'),ensure_ascii=False,indent=1)
