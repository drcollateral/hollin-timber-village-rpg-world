// refine.js PLATES OUT N : turns the coarse plate map into fine land. Uplift against river cutting (stream power, solved implicitly
// from the river mouths up, after Braun & Willett 2013 and Cordonnier 2016), shelves, wind-carried rain, lakes.
"use strict";
const fs=require("fs"),{Grid,noise}=require("./grid.js");
const [,,inp,out,NN]=process.argv,FIN=+NN||512,meta=JSON.parse(fs.readFileSync(inp+".json")),C=new Grid(meta.n),raw=fs.readFileSync(inp+".bin");
const all=new Float32Array(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.length)),F={};meta.keys.forEach((k,i)=>F[k]=all.subarray(i*C.N,(i+1)*C.N));
const {fbm,n3}=noise(meta.seed+99),clamp=(x,a,b)=>x<a?a:x>b?b:x,ss=(a,b,x)=>{x=clamp((x-a)/(b-a),0,1);return x*x*(3-2*x);};
const say=(...a)=>console.log(((Date.now()-t0)/1000).toFixed(0)+"s",...a),t0=Date.now();
// a map with a rim borrowed from the faces next door, so that readings run smoothly over the seams
class Pad{constructor(G,A){const n=G.n,w=this.w=n+4;this.G=G;this.P=new Float32Array(6*w*w);const P=this.P;
  for(let f=0;f<6;f++)for(let r=-2;r<n+2;r++)for(let c=-2;c<n+2;c++){let v;if(r>=0&&c>=0&&r<n&&c<n)v=A[(f*n+r)*n+c];else{const d=G.at(f,(c+.5)/n*2-1,(r+.5)/n*2-1);v=G.read(A,d[0],d[1],d[2]);}P[(f*w+r+2)*w+c+2]=v;}}
  get(x,y,z){const G=this.G,w=this.w;G.find(x,y,z);const u=G.u+2,v=G.v+2,c=u|0,r=v|0,s=u-c,t=v-r,i=(G.f*w+r)*w+c,P=this.P;return(P[i]*(1-s)+P[i+1]*s)*(1-t)+(P[i+w]*(1-s)+P[i+w+1]*s)*t;}}
const nbC=C.neighbours();
const blur=(A,k,nb=nbC)=>{let a=Float32Array.from(A);const N=a.length;for(;k--;){const b=new Float32Array(N);for(let i=0;i<N;i++){let s=a[i]*4,q=i*8;for(let j=0;j<8;j++)s+=a[nb[q+j]]*((j&1)?.7:1);b[i]=s/10.8;}a=b;}return a;};

// ---- climate, on the coarse grid
const e=blur(F.e,1),N=C.N,wet=new Float32Array(N),temp=new Float32Array(N),wx=new Float32Array(N),wy=new Float32Array(N),wz=new Float32Array(N);
{ const eS=blur(e,2),inland=blur(Float32Array.from(e,v=>v>0?1:0),14);
  for(let i=0;i<N;i++){const la=Math.asin(C.y[i])*57.3+7*n3(C.x[i]*2,C.y[i]*2,C.z[i]*2),a=Math.abs(la);temp[i]=28.5-.0085*la*la-Math.max(0,e[i])*6+4*n3(C.x[i]*3+7,C.y[i]*3,C.z[i]*3);
    const E=a<30?-Math.cos((a-12)*.0698):a<62?Math.sin((a-30)*.0982)*1.25:-.5,S=a<30?-.45*Math.sin(a*.105):a<62?.35:-.2,h=Math.hypot(C.x[i],C.z[i])||1e-6; // east part, and part toward the pole
    const ex=C.z[i]/h,ez=-C.x[i]/h,g=(la>0?1:-1)*S,nx=-C.y[i]*C.x[i]/h,ny=h,nz=-C.y[i]*C.z[i]/h;wx[i]=ex*E+nx*g;wy[i]=ny*g;wz[i]=ez*E+nz*g;}
  let m=new Float32Array(N).fill(.5);const pr=new Float32Array(N),st=.011;
  for(let k=0;k<260;k++){const o=new Float32Array(N);for(let i=0;i<N;i++){const x=C.x[i]-wx[i]*st,y=C.y[i]-wy[i]*st,z=C.z[i]-wz[i]*st,l=1/Math.hypot(x,y,z),j=C.idx(x*l,y*l,z*l);
      let v=C.read(m,x*l,y*l,z*l);const cap=Math.exp(.055*(clamp(temp[i],-25,30)-28)),a=Math.abs(Math.asin(C.y[i])*57.3);
      if(e[i]<0)v+=(cap-v)*.07;else v+=cap*.0035; // land gives a little back
      const lift=Math.max(0,eS[i]-Math.max(0,eS[j])),band=.55+1.1*Math.exp(-((a/11)**2))-.42*Math.exp(-(((a-26)/9)**2))+.35*Math.exp(-(((a-50)/13)**2));
      let r=v*(.021*band+Math.min(.4,lift*.42))+Math.max(0,v-cap)*.35;r=Math.min(r,v);o[i]=v-r;if(k>=180)pr[i]+=r;}m=o;}
  const s=blur(pr,7);for(let i=0;i<N;i++)wet[i]=s[i]/80*290; // about 0..3, 1 is well watered
  say("climate",[.1,.3,.5,.7,.9].map(q=>Float32Array.from([...wet].filter((_,i)=>e[i]>0)).sort()).map((a,i)=>a[a.length*[.1,.3,.5,.7,.9][i]|0].toFixed(2)).join(" "));
}
const Pe=new Pad(C,e),Pc=new Pad(C,blur(F.cont,1)),Pdf=new Pad(C,blur(Float32Array.from(F.df,v=>v<0?900:Math.min(v,900)),1)),Pd=new Pad(C,blur(F.dist,1)),Pw=new Pad(C,wet),Pt=new Pad(C,temp),Po=new Pad(C,blur(Float32Array.from(F.oro,v=>Math.min(v,300)),1));
const RAINQ=null;

function level(n,iters,prev,share){
  const G=new Grid(n),N=G.N,nb=G.neighbours(),KM=6371*Math.PI/2/n*.93,e0=new Float32Array(N),U=new Float32Array(N),z=new Float32Array(N),rain=new Float32Array(N),far=new Float32Array(N);
  const Pz=prev&&new Pad(prev.G,prev.z);
  for(let i=0;i<N;i++){const x=G.x[i],y=G.y[i],q=G.z[i],a=.028,f=6.5,dx=a*fbm(x*f+3,y*f,q*f,7,.6),dy=a*fbm(x*f,y*f+31,q*f,7,.6),dz=a*fbm(x*f,y*f,q*f+63,7,.6),l=1/Math.hypot(x+dx,y+dy,q+dz),X=(x+dx)*l,Y=(y+dy)*l,Z=(q+dz)*l;
    const c=Pe.get(X,Y,Z),ct=Pc.get(X,Y,Z),df=Pdf.get(X,Y,Z),old=Po.get(X,Y,Z);far[i]=Pd.get(X,Y,Z);{const b=.11,g=3.2,rx=x+b*fbm(x*g+80,y*g,q*g,5,.6),ry=y+b*fbm(x*g,y*g+80,q*g,5,.6),rz=q+b*fbm(x*g,y*g,q*g+80,5,.6),k=1/Math.hypot(rx,ry,rz);rain[i]=clamp(Pw.get(rx*k,ry*k,rz*k),.04,3);}
    const plains=(.34*fbm(x*4.2,y*4.2,q*4.2+9,6)+.12*n3(x*2+5,y*2,q*2))*ss(.3,.8,ct);
    let h=c+plains-.12*ct;
    // folds and thrusts run along the front that made them; strongest where the squeezing is young
    const hi=ss(.5,1.6,c),w=df/85+3.4*fbm(x*7,y*7,q*7+20,5,.6),fold=1-Math.abs(((w%1)+1)%1*2-1);
    const peaks=1+hi*(.26*(fold-.45)*(1-.6*ss(40,200,old))+1.25*fbm(x*15,y*15+4,q*15,6,.62));
    e0[i]=h;U[i]=h>0?Math.max(.02,h*(h>.5?1.38*peaks:1)):0;
    z[i]=prev?Pz.get(x,y,q)+(h>0?.05*(fbm(x*90,y*90,q*90,2))*Math.min(1,.2+h):0):h>0?.02+.12*h+.03*n3(x*60,y*60,q*60):h;
  }
  const sea=new Uint8Array(N);for(let i=0;i<N;i++){sea[i]=(prev?z[i]<=0&&e0[i]<.08:e0[i]<=0)?1:0;if(sea[i])z[i]=Math.min(e0[i],prev?z[i]:0,-.002);}
  // inland puddles are not sea
  {const seen=new Int32Array(N),st=new Int32Array(N);let id=0;for(let i=0;i<N;i++)if(sea[i]&&!seen[i]){id++;let h=0,m=0;st[m++]=i;seen[i]=id;while(h<m){const a=st[h++];for(let k=0;k<8;k++){const j=nb[a*8+k];if(sea[j]&&!seen[j]){seen[j]=id;st[m++]=j;}}}if(m<N*.00035)for(let k=0;k<m;k++){sea[st[k]]=0;z[st[k]]=.03;U[st[k]]=.03;}}}
  const fill=new Float32Array(N),rec=new Int32Array(N),ord=new Int32Array(N),A=new Float32Array(N),done=new Uint8Array(N),hk=new Float32Array(N+1),hi=new Int32Array(N+1);let hn=0;
  const push=(k,i)=>{let p=hn++;while(p>0){const q=(p-1)>>1;if(hk[q]<=k)break;hk[p]=hk[q];hi[p]=hi[q];p=q;}hk[p]=k;hi[p]=i;},pop=()=>{const r=hi[0],k=hk[--hn],i=hi[hn];let p=0;for(;;){let c=2*p+1;if(c>=hn)break;if(c+1<hn&&hk[c+1]<hk[c])c++;if(hk[c]>=k)break;hk[p]=hk[c];hi[p]=hi[c];p=c;}hk[p]=k;hi[p]=i;return r;};
  function route(){done.fill(0);hn=0;let m=0;for(let i=0;i<N;i++)if(sea[i]){done[i]=1;fill[i]=z[i];rec[i]=i;}
    for(let i=0;i<N;i++)if(sea[i])for(let k=0;k<8;k++){const j=nb[i*8+k];if(!done[j]){done[j]=1;rec[j]=i;fill[j]=Math.max(z[j],1e-4);push(fill[j],j);}}
    while(hn){const i=pop();ord[m++]=i;let b=rec[i],s=0;for(let k=0;k<8;k++){const j=nb[i*8+k];if(!done[j]){done[j]=1;rec[j]=i;fill[j]=Math.max(z[j],fill[i]+2e-6);push(fill[j],j);}else if(fill[j]<fill[i]||sea[j]){const g=(fill[i]-Math.max(0,fill[j]))/((k&1)?1.414:1);if(g>s){s=g;b=j;}}}rec[i]=b;}
    for(let i=0;i<N;i++)A[i]=0;for(let k=m-1;k>=0;k--){const i=ord[k];A[i]+=KM*KM*rain[i];A[rec[i]]+=A[i];}return m;}
  const KT=2.3*share,cell=Math.sqrt(KM*KM);let m;
  for(let t=0;t<iters;t++){m=route();const F0=KT/iters/KM;for(let k=0;k<m;k++){const i=ord[k],r=rec[i],zr=sea[r]?0:z[r];let v=z[i]+(prev?U[i]*share*.9:U[i])/iters;const f=F0*Math.sqrt(A[i])*(.55+.45*Math.min(1.5,rain[i]));if(fill[i]>z[i]+1e-5)v+=(fill[i]-z[i])*.7;v=(v+f*zr)/(1+f);z[i]=Math.max(v,.0015,Math.min(v,zr));}
    // slopes too steep to stand slump
    for(let k=0;k<m;k++){const i=ord[k],lim=(sea[rec[i]]?0:z[rec[i]])+KM*.085;if(z[i]>lim)z[i]=lim+(z[i]-lim)*.5;}
    if(t%8===0)say("level",n,"pass",t);}
  return{G,N,nb,KM,z,sea,e0,far,rain,route,fill,rec,A,ord};
}
let L=level(Math.min(FIN,512),34,null,1);if(FIN>512)L=level(FIN,9,L,.22);
const {G,nb,KM,z,sea,far,rain}=L,M=G.N;
// shelves: wide on quiet shores, narrow where the sea floor goes under
{const d=new Float32Array(M).fill(1e9),q=new Int32Array(M*3);let n=0;for(let i=0;i<M;i++)if(!sea[i]){for(let k=0;k<8;k++)if(sea[nb[i*8+k]]){d[i]=0;q[n++]=i;break;}}
 for(let h=0;h<n;h++){const i=q[h];if(d[i]>520)continue;for(let k=0;k<8;k++){const j=nb[i*8+k];if(!sea[j])continue;const v=d[i]+KM*((k&1)?1.414:1);if(v<d[j]-.5){d[j]=v;if(n<q.length)q[n++]=j;}}}
 for(let i=0;i<M;i++)if(sea[i]){const x=G.x[i],y=G.y[i],w=G.z[i],W=Math.max(9,(24+120*ss(350,1100,far[i]))*(1+3.2*fbm(x*4,y*4+70,w*4,5)));const D=d[i];const s=ss(W,W+110,D),deep=Math.min(L.e0[i],-1.2)+.22*fbm(x*22,y*22,w*22,4);z[i]=D<W?-.015-.13*D/Math.max(W,1):-.145*(1-s)+deep*s;}}
// lakes: hollows that ice, faulting and chance have left, where there is rain to fill them
const lake=new Float32Array(M);{const keep=z.slice();for(let i=0;i<M;i++)if(!sea[i]){const x=G.x[i],y=G.y[i],w=G.z[i],ice=ss(.62,.82,Math.abs(y)),h=n3(x*26,y*26,w*26+8)+.6*n3(x*61,y*61,w*61);z[i]=Math.max(.001,z[i]-(.03+.05*ice)*Math.max(0,h-.42+.22*ice)*3*(z[i]<2?1:.4));}
 L.route();for(let i=0;i<M;i++)if(!sea[i]){const d=L.fill[i]-z[i];if(d>.012&&rain[i]>.3){lake[i]=d;z[i]=L.fill[i];}}
 const seen=new Uint8Array(M),st=new Int32Array(M);for(let i=0;i<M;i++)if(lake[i]&&!seen[i]){let h=0,m=0;st[m++]=i;seen[i]=1;while(h<m){const a=st[h++];for(let k=0;k<8;k++){const j=nb[a*8+k];if(lake[j]&&!seen[j]){seen[j]=1;st[m++]=j;}}}if(m*KM*KM<700)for(let k=0;k<m;k++)lake[st[k]]=0;}}
const T=new Float32Array(M),lapse=new Float32Array(M);for(let i=0;i<M;i++)T[i]=Pt.get(G.x[i],G.y[i],G.z[i])+6*Math.max(0,Pe.get(G.x[i],G.y[i],G.z[i]))-6*Math.max(0,z[i]);
let hi=0,ln=0,lk=0;for(let i=0;i<M;i++){hi=Math.max(hi,z[i]);ln+=!sea[i];lk+=lake[i]>0;}
fs.writeFileSync(out+".json",JSON.stringify({seed:meta.seed,n:G.n,keys:["z","lake","A","T","rain"]}));fs.writeFileSync(out+".bin",Buffer.concat([z,lake,L.A,T,rain].map(a=>Buffer.from(a.buffer))));
say("done land",(ln/M).toFixed(3),"high",hi.toFixed(2),"lake cells",lk);
