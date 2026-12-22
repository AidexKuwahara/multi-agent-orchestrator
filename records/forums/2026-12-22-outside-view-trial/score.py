import json,re
key=json.load(open('key.json')); W={1:'パート',2:'初心者',3:'対照1',4:'対照2'}
txt=dict(re.findall(r'^([AB]\d\d): (.*)$',open('q-judge.md').read(),re.M))
J={}
for j in (1,2):
    d={}
    for l in open(f'j{j}.md'):
        p=[x.strip() for x in l.rstrip('\n').split('\t')]
        if re.fullmatch(r'[AB]\d\d',p[0]): d[p[0]]=p[1:]
    J[j]=d; print('採点',j,len(d),'件')
    by={i:{'N':0,'C':0,'X':0,'H':0} for i in W}; cl={i:set() for i in W}
    for k,v in d.items():
        s=key[k][0]; by[s][v[0]]+=1
        if v[0]=='N':
            cl[s].add(v[1]); by[s]['H']+=v[2]=='H'
    for i in W: print(' ',W[i],by[i],'新しい趣旨',len(cl[i]),'ほか3人に無い',len(cl[i]-set().union(*(cl[x] for x in W if x!=i))))
    for b,o in ((3,(4,1,2)),(4,(3,1,2))):
        print('  ',W[b],'に足すと増える新しい趣旨:',{W[x]:len(cl[x]-cl[b]) for x in o})
    print('   対照2人の後に足すと:',{W[x]:len(cl[x]-cl[3]-cl[4]) for x in (1,2)})
print('判定の一致',sum(J[1][k][0]==J[2][k][0] for k in key),'/',len(key),' N一致',sum(J[1][k][0]==J[2][k][0]=='N' for k in key))
for k in sorted(key): print(k,W[key[k][0]],J[1][k][:3],J[2][k][:3],txt[k][:75])
