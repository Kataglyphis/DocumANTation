// The shaders of the chip city: a height field seen by a lens, its light, and the finished picture.

const START = `#version 300 es
precision highp float;
precision highp int;
in vec2 v;
out vec4 o;
`;

const HASH = `
float hash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * .1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}
`;

export const CORNERS = `#version 300 es
out vec2 v;
void main() {
  vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
  v = p;
  gl_Position = vec4(p * 2. - 1., 0, 1);
}`;

// What every pass over the *count* districts shares: the drawings and how far each one is lit.
const board = count => `${START}${HASH}
uniform sampler2D uH,uC,uL,uD,uE;
uniform vec4 uB[${count}];
uniform float uOn[${count}];
uniform float uAm[${count}];
uniform float uTurn,uT;
uniform vec3 uTint;
// One hue for all light, white where it is brightest.
vec3 turned(vec3 c) {
  float l = dot(c, vec3(.45, .45, .1));
  return mix(c, l * mix(uTint, vec3(1), clamp(l * 1.1 - .25, 0., 1.)), uTurn);
}
float lit(vec2 p){
  for(int i=0;i<${count};i++){
    vec4 b=uB[i];
    vec2 q=(p-b.xy)/b.zw;
    if(q.x>-.01&&q.x<1.01&&q.y>-.01&&q.y<1.01){
      float w=uOn[i]*1.7-.55*q.x-.15*q.y-.18*hash(floor(p*.8));
      float f=smoothstep(0.,.22,w);
      f+=1.6*exp(-pow((w-.2)/.13,2.))*step(.01,uOn[i])*step(uOn[i],.999);
      return f*uAm[i]*(.93+.07*sin(uT*2.3+float(i)*1.7+hash(floor(p))*5.));
    }
  }
  return 0.;
}
`;

// All light of the board from above, which its surroundings pick up again.
export const glowing = count => `${board(count)}
void main(){
  vec2 p=v*vec2(160,90);
  vec3 l=pow(texture(uL,v).rgb,vec3(2.2));
  o=vec4(turned(l)*lit(p)*.8+pow(texture(uD,v).rgb,vec3(2.0))*2.2,1);
}
`;

// One look through the lens; many of them make sharp edges, soft focus and motion.
export const seen = count => `${board(count)}
uniform vec3 uCam,uX,uY,uZ;
uniform vec2 uShift;
uniform float uFov,uFocus,uAp,uExp;
uniform vec4 uJ;
uniform vec3 uRing;
const vec2 SZ=vec2(160,90);
float hgt(vec2 p,float l){
  vec2 u=p/SZ;
  if(u.x<0.||u.y<0.||u.x>1.||u.y>1.)return .1;
  return textureLod(uH,u,l).r*6.;
}
vec3 E(vec2 p,float l){
  return textureLod(uE,p/SZ,l).rgb;
}
void main(){
  vec2 px=(gl_FragCoord.xy+uJ.xy)/vec2(1920,1080)*2.-1.;
  px-=uShift;
  px.x*=1.77778;
  vec3 d=normalize(uZ+uFov*(px.x*uX+px.y*uY));
  vec3 f=uCam+d*uFocus/dot(d,uZ);
  vec3 ro=uCam+uAp*(uJ.z*uX+uJ.w*uY);
  d=normalize(f-ro);
  float r0=hash(gl_FragCoord.xy+uJ.xy*517.);
  vec3 L=normalize(vec3(-.55,-.62,.62));
  vec3 c=vec3(0);
  float t=1e3;
  vec3 night=vec3(.0035,.0085,.0078);
  if(d.z<-.004){
    float a=max(0.,(5.6-ro.z)/d.z),b=(.05-ro.z)/d.z;
    b=min(b,a+90.);
    float n=150.,s=(b-a)/n,x=a+s*r0;
    bool hit=false;
    for(int i=0;i<150;i++){
      vec3 p=ro+d*x;
      if(p.z<hgt(p.xy,clamp(log2(x*.022*uFov*4.),0.,3.))){
        hit=true;
        break;
      }
      x+=s;
    }
    if(!hit)x=b;
    float lo=x-s,hi=x;
    for(int i=0;i<7;i++){
      float m=(lo+hi)*.5;
      vec3 p=ro+d*m;
      if(p.z<hgt(p.xy,0.))hi=m;
      else lo=m;
    }
    t=hi;
    vec3 p=ro+d*t;
    float e=.045+t*.0004;
    float hx=hgt(p.xy+vec2(e,0),0.)-hgt(p.xy-vec2(e,0),0.),hy=hgt(p.xy+vec2(0,e),0.)-hgt(p.xy-vec2(0,e),0.);
    float hc=hgt(p.xy,0.);
    float side=smoothstep(.03,.16,hgt(p.xy-d.xy*.09,0.)<p.z-.02?max(0.,hgt(p.xy+d.xy*.07,0.)-p.z):0.);
    vec3 nt=normalize(vec3(-hx,-hy,2.*e*1.6));
    vec3 nn=length(vec2(hx,hy))>.02?normalize(vec3(-hx,-hy,.02)):vec3(-normalize(d.xy),0);
    vec3 N=normalize(mix(nt,nn,side));
    vec2 u=p.xy/SZ;
    bool on=u.x>0.&&u.y>0.&&u.x<1.&&u.y<1.;
    vec3 al=on?pow(texture(uC,u).rgb,vec3(2.2)):vec3(.0025,.006,.0055);
    if(!on){
      vec2 g=abs(fract(p.xy*vec2(.16,.22))-.5);
      al+=vec3(.012,.02,.016)*smoothstep(.488,.497,max(g.x,g.y))*step(.45,hash(floor(p.xy*vec2(.16,.22))));
    }
    al*=.86+.28*hash(floor(p.xy*22.));
    float sh=1.;
    for(int i=1;i<=18;i++){
      float q=(float(i)+r0-.5)*.36;
      vec3 z=p+N*.03+L*q;
      sh=min(sh,1.-smoothstep(0.,.25+.06*q,hgt(z.xy,1.)-z.z));
    }
    float ao=clamp(1.-.30*(hgt(p.xy,4.5)-p.z)-.20*(hgt(p.xy,6.)-p.z),.25,1.25);
    float nl=max(0.,dot(N,L));
    vec3 key=vec3(.62,.86,.84)*2.4;
    c=al*(key*nl*sh+vec3(.10,.19,.18)*ao);
    vec3 gi=vec3(0);
    vec2 o2=N.xy*1.4;
    gi+=E(p.xy+o2,3.)*.55+E(p.xy+o2*1.8,4.5)*.9+E(p.xy+o2*3.,6.)*1.1;
    c+=(al*1.5+.012)*gi*ao*.8;
    vec3 R=reflect(d,N);
    float fr=.05+.6*pow(1.-max(0.,dot(N,-d)),5.);
    float box=smoothstep(.93,.985,dot(R,normalize(vec3(-.35,-.8,.55))))*.9+smoothstep(.80,1.,dot(R,normalize(vec3(.7,-.5,.35))))*.22;
    c+=box*vec3(.75,1.,.95)*(.05+al*1.6)*sh+fr*E(p.xy+R.xy*3.,4.)*.55;
    if(on){
      float li=lit(p.xy);
      vec3 em=pow(texture(uL,u).rgb,vec3(2.2));
      c+=turned(em)*li*mix(1.25,.5,side)*(1.+.25*smoothstep(.75,1.,em.g));
      c+=pow(texture(uD,u).rgb,vec3(2.0))*2.2*(1.-.5*side);
    }
    if(uRing.z>0.){
      float q=length((p.xy-uRing.xy)*vec2(1,1))-uRing.z;
      c+=vec3(1.,.62,.25)*(.9*exp(-q*q*.35)+.12*exp(-abs(q)*.22)*step(q,0.))*exp(-uRing.z*.022);
    }
  }
  vec3 haze=vec3(0);
  if(d.z<-.004){
    float a=max(0.,(9.-ro.z)/d.z);
    float s=(min(t,a+80.)-a)/10.;
    for(int i=0;i<10;i++){
      float x=a+(float(i)+r0)*s;
      vec3 p=ro+d*x;
      haze+=E(p.xy,5.2)*exp(-max(0.,p.z-.6)*.42)*s;
    }
    haze*=.010;
  }
  float fog=1.-exp(-max(0.,t-120.)*.014);
  c=mix(c,night,clamp(fog,0.,1.))+haze;
  o=vec4(min(c*uExp,vec3(40.)),1);
}
`;

// Half the size, and on the first step only what is bright.
export const SMALLER = `${START}
uniform sampler2D uA;
uniform vec2 uP;
uniform float uG;
void main(){
  vec3 s=texture(uA,v).rgb*4.;
  for(int i=0;i<4;i++){
    vec2 k=vec2(i&1,i>>1)*2.-1.;
    s+=texture(uA,v+k*uP).rgb*2.+texture(uA,v+vec2(k.x,0)*uP*2.*float(i<2)+vec2(0,k.y)*uP*2.*float(i>=2)).rgb;
  }
  s/=16.;
  if(uG>0.){
    s*=uG;
    float l=max(s.r,max(s.g,s.b));
    s*=smoothstep(.55,1.9,l);
  }
  o=vec4(s,1);
}
`;

export const LARGER = `${START}
uniform sampler2D uA;
uniform vec2 uP;
uniform float uK;
void main(){
  vec3 s=vec3(0);
  for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++)s+=texture(uA,v+vec2(x,y)*uP).rgb*float((2-abs(x))*(2-abs(y)));
  o=vec4(s/16.*uK,1);
}
`;

// The lens, the film's tones and its grain.
export const FINISHED = `${START}${HASH}
uniform sampler2D uA,uM;
uniform float uN,uT,uFade,uBl;
void main(){
  vec2 q=v-.5;
  vec3 c=vec3(texture(uA,v+q*.0011).r,texture(uA,v).g,texture(uA,v-q*.0011).b)/uN;
  c+=texture(uM,v).rgb*uBl;
  c*=1.-.62*smoothstep(.25,.95,length(q*vec2(1.05,1.)));
  c*=uFade;
  c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);
  c=pow(clamp(c,0.,1.),vec3(1./2.2));
  c=mix(c,c*c*(3.-2.*c),.22);
  c=max(vec3(0),mix(vec3(dot(c,vec3(.3,.59,.11))),c,1.28));
  c+=(hash(gl_FragCoord.xy+fract(uT)*917.)-.5)*.018;
  o=vec4(c,1);
}
`;
