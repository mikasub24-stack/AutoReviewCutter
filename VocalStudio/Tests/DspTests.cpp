#include "Dsp.h"
#include "LiveLevel.h"
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <stdexcept>
void check(bool ok,const char* what){if(!ok)throw std::runtime_error(what);}
int main(){try{
 for(double rate:{44100.,48000.,96000.}){
    {
        vocal::LiveLevel insert;
        insert.prepare(rate);
        auto measure=[&](float amp,double hz){
            double sum=0;
            for(int i=0;i<int(rate*.65);++i){
                float l=amp*float(std::sin(2*vocal::pi*hz*i/rate)),r=l;
                insert.process(l,r);
                check(l==r&&std::isfinite(l),"linked mic");
                if(i>rate*.48)sum+=l*l;
            }
            return std::sqrt(sum/(rate*.17));
        };
        const auto small=measure(.01f,220),big=measure(.1f,220),again=measure(.01f,220);
        check(big>small&&big<small*5&&std::abs(small-again)<.02*small,"live dynamic range and recovery");
        check(measure(.0003f,220)>.0001,"fading vowel was gated");
        insert.reset();const auto boom=measure(.001f,235);
        insert.reset();const auto clarity=measure(.001f,1420);
        check(clarity>1.3*boom,"live low-mid control");
        auto weakNote=[&](bool external){
            insert.reset();
            double power=0;
            const int n=int(rate*.5);
            for(int i=0;i<n;++i){
                float l=.0015f*float(std::sin(2*vocal::pi*262*i/rate)),r=l;
                insert.process(l,r,external);
                check(l==r&&std::isfinite(l),"external EQ preserves stereo-linked leveling");
                if(i>n/2)power+=l*l;
            }
            return power;
        };
        const auto native=weakNote(false),external=weakNote(true);
        check(external>1.08*native&&native>1.e-8,"external EQ replaces internal EQ without losing quiet notes");
    }
    auto a=vocal::livePreset(false),b=vocal::livePreset(true);
    check(!a.liveV4&&b.liveV4&&a.v3Color==b.v3Color&&b.decaySeconds>a.decaySeconds,"two live profiles");
    vocal::VocalChain old,stage,dry;old.prepare(rate);stage.prepare(rate);dry.prepare(rate);
    old.setParameters(a);stage.setParameters(b);
    auto muted=b;muted.shortReverb=muted.reverb=muted.delay=0;
    dry.setParameters(muted);
    double change=0,stereo=0,baseline=0,tail=0;
    for(int i=0;i<int(rate*1.35);++i){
        const double t=i/rate;
        const float x=t<.68?float(.09*std::sin(2*vocal::pi*191*t)+.013*std::sin(2*vocal::pi*1910*t)):0.f;
        float l=x,r=x,u=x,v=x,j=x,k=x,ol,orr,sl,sr,dl,dr;
        old.processDry(l,r);stage.processDry(u,v);dry.processDry(j,k);
        check(l==u&&r==v,"V4 changed the pre-tuner mic");
        old.processAmbience(l,r,false,&ol,&orr);stage.processAmbience(u,v,false,&sl,&sr);dry.processAmbience(j,k,false,&dl,&dr);
        check(dl==sl&&dr==sr&&j==dl&&k==dr,"V4 dry is independent of FX and silent returns really mute");
        check(std::isfinite(u)&&std::isfinite(v)&&std::abs(u)<1&&std::abs(v)<1,"V4 finite and bounded");
        change+=(ol-sl)*(ol-sl);stereo+=(u-v)*(u-v);baseline+=(l-r)*(l-r);
        if(t>.83)tail+=u*u+v*v;
    }
    check(change>.01&&stereo>baseline*1.2&&tail>1.e-5,"V4 dry change, stereo and late energy");
    for(int i=0;i<int(rate);++i){
        if(i%512==0)stage.setParameters((i/512)%2?a:b);
        float l=float(.09*std::sin(2*vocal::pi*173*i/rate)),r=l;
        stage.process(l,r);
        check(std::isfinite(l+r)&&std::max(std::abs(l),std::abs(r))<1,"rapid live selection");
    }
    vocal::VoiceRide light,strong;
    light.prepare(rate);strong.prepare(rate);
    float g=1,h=1;
    for(int i=0;i<int(rate);++i){
        g=light.next(.045f,.045f,.08f,.08f,.8f);
        h=strong.next(.045f,.045f,.08f,.08f,.8f,true);
    }
    check(h>g+.15f&&h<=2.201f,"V4 bounded backing adaptation");
 }
 {
    auto v3=vocal::preset(5);
    check(v3.v3Color==.8f&&v3.ride==.8f&&v3.delay<.06f&&v3.reverbDuck>.5f,"V3 default voicing and room");
    for(double sr:{44100.,48000.,96000.}){
        vocal::V3Tone tone;tone.prepare(sr);
        vocal::VoiceRide rider;rider.prepare(sr);
        auto energy=[&](double hz){
            tone.reset();double a=0,b=0;
            for(int i=0;i<int(sr*.5);++i){
                float x=.09f*std::sin(2*vocal::pi*hz*i/sr),y=x;
                tone.process(x,y,.8f);
                check(x==y&&std::isfinite(x),"V3 keeps centre stable");
                if(i>int(sr*.2)){a+=x*x;b+=.09*.09*std::pow(std::sin(2*vocal::pi*hz*i/sr),2);}
            }
            return std::sqrt(a/b);
        };
        check(energy(530)>1.09&&energy(6100)<.96,"vowel lift with sibilant control");
        tone.reset();float a=.07f,b=-.01f;tone.process(a,b,0);
        check(a==.07f&&b==-.01f,"V3 zero is neutral");
        float g=1;
        for(int i=0;i<int(sr);++i)g=rider.next(.032f,.032f,.09f,.09f,.8f);
        check(g>1.6f&&g<1.81f,"bounded vocal lift");
        for(int i=0;i<int(sr);++i)g=rider.next(0,0,.1f,.1f,.8f);
        check(g<1.001f,"ride releases on vocal gaps");
        rider.reset();
        for(int i=0;i<int(sr);++i)g=rider.next(.032f,.032f,0,0,.8f);
        check(g==1.f,"no boost without backing");
    }
 }
 for(double sr:{44100.,48000.,96000.}){
    vocal::V3Finish polish;polish.prepare(sr);
    auto trial=[&](bool processing){
        polish.reset();std::array<double,5> e{};
        for(int n=0;n<int(sr*.99);++n){
            const auto t=n/sr;
            const auto sine=[&](double hz){return std::sin(2*vocal::pi*hz*t);};
            const bool air=t>=.34&&t<.60;
            float x=static_cast<float>(air?.013*(sine(2703)+sine(4375)+sine(5157)+sine(440)):(t<.34?.14:.036)*(sine(197)+.31*sine(394)));
            float l=x,r=x;
            polish.process(x,l,r,processing?.8f:0.f);
            check(l==r&&std::isfinite(l)&&std::abs(l)<1.f,"stable stereo-linked V3 finish");
            if(!processing)check(l==x,"finish neutral with V3 disabled");
            if(t>.20&&t<.33)e[0]+=l*l;
            if(t>.34&&t<.35)e[1]+=l*l;
            if(t>.48&&t<.58)e[2]+=l*l;
            if(t>.62&&t<.65)e[3]+=l*l;
            if(t>.84&&t<.98)e[4]+=l*l;
        }
        return e;
    };
    const auto raw=trial(false),wet=trial(true);
    check(wet==trial(true),"repeatable reset");
    check(wet[1]>.24*raw[1]&&wet[2]<.32*raw[2]&&wet[3]>.55*raw[3],"preserve onset, soften breath, reopen on vowel");
    check(wet[4]/wet[0]>1.7*raw[4]/raw[0],"reduce sustained syllable level spread");
    vocal::VocalChain a,b;a.prepare(sr);b.prepare(sr);
    auto q=vocal::preset(5);a.setParameters(q);q.reverb=0;q.delay=.2f;q.decaySeconds=3.6f;b.setParameters(q);
    double diff=0;
    for(int i=0;i<int(sr*.35);++i){
        float x=.08f*std::sin(float(2*vocal::pi*190*i/sr)),l=x,r=x,u=x,v=x,al,ar,bl,br;
        a.processAmbience(l,r,false,&al,&ar);b.processAmbience(u,v,false,&bl,&br);
        check(al==bl&&ar==br,"V3 dry vocal is sample-identical when editing room and echo");
        diff+=(l-u)*(l-u)+(r-v)*(r-v);
    }
    check(diff>.01,"V3 wet signal responds to room controls");
 }
 check(std::abs(vocal::rideDryVocal(.30f,.20f,1.5f)-.40f)<1e-6f
       &&vocal::rideDryVocal(.07f,0,1.7f)==.07f,"rider must not boost wet returns");
 check(std::abs(vocal::dbToGain(-6)-.501187f)<.00001f,"dB conversion");
 vocal::Delay d;d.prepare(48000,.1);d.push(1);check(d.tap(1)==1,"delay exact sample");d.reset();check(d.tap(1)==0,"delay clears");
 // A diffuser may spread an impulse or rotate phase, but must not boost colour.
 for(double rate:{44100.,48000.,96000.}){
  vocal::Delay diffuser;diffuser.prepare(rate,.009);const auto samples=static_cast<std::size_t>(rate*.005);
  double energy=0;for(int i=0;i<static_cast<int>(rate);++i){const float y=diffuser.diffuse(i==0?1.0f:0.0f,samples);energy+=y*y;}
  check(std::abs(energy-1)<1e-6,"diffuser conserves impulse energy");
  for(double hz:{73.,220.,1000.,3500.,8000.}){
   diffuser.reset();double input=0,output=0;
   for(int i=0;i<static_cast<int>(rate*2);++i){const float x=.1f*static_cast<float>(std::sin(2*vocal::pi*hz*i/rate));const float y=diffuser.diffuse(x,samples);if(i>=rate){input+=x*x;output+=y*y;}}
   check(std::abs(10*std::log10(output/input))<.02,"diffuser has unity steady-state magnitude across voice band");
  }
  diffuser.reset();for(int i=0;i<static_cast<int>(rate*.1);++i)check(diffuser.diffuse(0,samples)==0,"diffuser reset clears tail");
 }
 vocal::Biquad hp;hp.configure(vocal::Biquad::highPass,48000,100,.707);float dc=0;for(int i=0;i<48000;++i)dc=hp.tick(1);check(std::abs(dc)<.00001,"highpass rejects DC");
 vocal::Limiter limiter;limiter.prepare(48000);check(limiter.latency()==48,"limiter reported latency");
 for(int i=0;i<200000;++i){float l=4*std::sin(i*.04f),r=-l;limiter.process(l,r);check(std::abs(l)<=.891251f&&std::isfinite(r),"limiter ceiling");}
 limiter.reset();float l=std::numeric_limits<float>::infinity(),rr=std::numeric_limits<float>::quiet_NaN();limiter.process(l,rr);check(std::isfinite(l)&&std::isfinite(rr),"nonfinite containment");
 for(double rate:{44100.,48000.,96000.,192000.}){vocal::VocalChain chain;chain.prepare(rate);chain.setParameters(vocal::preset(2));double energy=0;for(int i=0;i<static_cast<int>(rate*2);++i){float a=.18f*std::sin(static_cast<float>(i*2*vocal::pi*220/rate)),b=a;chain.process(a,b);check(std::isfinite(a)&&std::abs(a)<10,"stable vocal chain");energy+=a*a;}check(energy>1,"vocal chain not silent");}
 vocal::VocalChain a,b;a.prepare(48000);b.prepare(48000);auto p=vocal::preset(1);a.setParameters(p);b.setParameters(p);for(int i=0;i<9000;++i){float x=.2f*std::sin(i*.03f),y=x,u=x,v=x;a.process(x,y);b.process(u,v);check(x==u&&y==v,"deterministic block-independent DSP");}
 p.bypass=true;a.setParameters(p);l=.123f;rr=-.456f;a.process(l,rr);check(l==.123f&&rr==-.456f,"bit exact FX bypass");
 // Post-Auto-Tune studio ambience is a parallel return: amount does not turn down
 // the immediate vocal, and either slider can run without the other.
 auto measureSpace=[](float reverb,float echo){
  vocal::VocalChain fx;fx.prepare(48000);vocal::VocalParameters q;
  q.reverb=reverb;q.delay=echo;q.delayMs=240;q.delayFeedback=.28f;
  q.preDelayMs=25;q.decaySeconds=1.6f;fx.setParameters(q);
  double room=0,repeat=0,stereo=0;
  for(int i=0;i<48000;++i){
   float a=i==0?.2f:0,b=a; fx.processAmbience(a,b);
   check(std::isfinite(a)&&std::isfinite(b),"ambience output finite");
   const float dry=i==0?.2f:0;
   check(std::abs(fx.effectsPeak()-std::max(std::abs(a-dry),std::abs(b-dry)))<1e-7f,"FX meter measures returns, not direct vocal");
   if(i==0)check(a==.2f&&b==.2f,"room/echo mix retains the direct gain");
   if(i>=480&&i<4000){room+=a*a+b*b;stereo+=(a-b)*(a-b);}
   if(i>=11520&&i<11800)repeat+=a*a+b*b;
  }
  if(reverb>0)check(room>1e-5&&stereo>1e-5,"room produces stereo reflections");
  else check(room==0,"echo does not inject any room");
  if(echo>0&&reverb==0)check(repeat>1e-5,"echo repeats at its delay time");
  if(echo==0&&reverb==0)check(repeat==0,"zero sends produce no tail");
 };
 measureSpace(.3f,0);measureSpace(0,.2f);measureSpace(0,0);
 // Two returns can sound together but neither changes the direct signal.
 for(double sr:{44100.,48000.,96000.}){
  vocal::VocalChain shortOnly,longOnly,both;
  shortOnly.prepare(sr);longOnly.prepare(sr);both.prepare(sr);
  vocal::VocalParameters param;param.delay=0;param.decaySeconds=2.4f;
  param.reverb=0;param.shortReverb=.24f;shortOnly.setParameters(param);
  param.reverb=.28f;param.shortReverb=0;longOnly.setParameters(param);
  param.shortReverb=.24f;both.setParameters(param);
  double shortEarly=0,shortLate=0,longLate=0;
  for(int i=0;i<int(sr*2);++i){
   const float input=i==0?.18f:0;
   float sl=input,srChannel=input,ll=input,lr=input,bl=input,br=input;
   shortOnly.processAmbience(sl,srChannel);longOnly.processAmbience(ll,lr);both.processAmbience(bl,br);
   check(std::abs(bl-(sl+ll-input))<2e-7f&&std::abs(br-(srChannel+lr-input))<2e-7f,"two parallel returns sum without doubling direct sound");
   if(i<int(sr*.1))shortEarly+=i>0?sl*sl+srChannel*srChannel:0;
   if(i>int(sr*.55)){shortLate+=sl*sl+srChannel*srChannel;longLate+=ll*ll+lr*lr;}
  }
  check(shortEarly>1e-5&&shortLate<shortEarly*1e-5&&longLate>shortLate*100,"short room is audible early and distinct from a long tail");
 }

 // Smoke-test the audible studio preset on a vocal-like phrase. It should
 // stay present at the phrase end and retain direct definition.
 {
  vocal::VocalChain fx;fx.prepare(48000);vocal::VocalParameters q;
  q.shortReverb=.15f;q.reverb=.28f;q.delay=.12f;q.delayMs=230;q.delayFeedback=.25f;
  q.decaySeconds=1.9f;q.preDelayMs=33;q.damping=.63f;q.reverbDuck=.27f;fx.setParameters(q);
  double direct=0,tail=0;
  for(int i=0;i<40000;++i){
   const double t=i/48000.,phi=2*vocal::pi*(207*t+.2*std::sin(2*vocal::pi*4.8*t));
   const float input=i<24000?static_cast<float>((.18*std::sin(phi)+.062*std::sin(phi*3)+.043*std::sin(phi*5))*(.76+.24*std::sin(t*11))):0;
   float l=input,r=input;fx.processAmbience(l,r);
   if(i>=4800&&i<24000)direct+=input*input;
   if(i>=24000)tail+=l*l;
   check(std::isfinite(l)&&std::abs(l)<.65f,"studio preset stays in range on test phrase");
  }
  const double ratio=(tail/16000)/(direct/19200);
  check(ratio>.025&&ratio<.32,"studio preset tail audible but not louder than direct");
  q.bypass=true;fx.setParameters(q);float l=.12f,r=.08f;fx.processAmbience(l,r);
  check(l==.12f&&r==.08f&&fx.effectsPeak()==0,"bypass clears wet meter and preserves direct vocal");
 }
 // The external stereo room receives the direct vocal exactly once. It
 // must suppress both legacy reverbs, but must never suppress the direct vocal.
 {vocal::VocalChain chain;chain.prepare(48000);vocal::VocalParameters q;
  q.reverb=.4f;q.shortReverb=.3f;q.delay=0;chain.setParameters(q);
  for(int i=0;i<48000;++i){
   const float dry=i==0?.21f:0;
   float a=dry,b=dry,feedL=-1,feedR=-1;
   chain.processAmbience(a,b,true,&feedL,&feedR);
   check(a==dry&&b==dry&&feedL==dry&&feedR==dry&&chain.effectsPeak()==0,
   "external room gets a clean single send with legacy reverb muted");
  }
  q.bypass=true;chain.setParameters(q);float a=.9f,b=.9f,L=-1,R=-1;
  chain.processAmbience(a,b,true,&L,&R);
  check(a==.9f&&b==.9f&&L==0&&R==0,"bypass never feeds external room");
 }
 // Prepared EQ is a gain-neutral alternative curve: it cuts the harsh
 // band without changing the standalone peak meter or other saved knobs.
 for(double hz:{185.,930.,3100.,8500.}){
  vocal::VocalChain raw,mix;raw.prepare(48000);mix.prepare(48000);vocal::VocalParameters p;
  p.reverb=0;p.delay=0;p.bodyLift=.1f;raw.setParameters(p);
  p.preparedEq=true;mix.setParameters(p);double before=0,after=0;
  for(int i=0;i<48000;++i){
   float l=.17f*std::sin(2*vocal::pi*hz*i/48000),r=l,a=l,b=r;
   raw.processAmbience(l,r);mix.processAmbience(a,b);
   if(i>24000){before+=l*l;after+=a*a;}
  }
  const auto db=10*std::log10(after/before);
  if(hz==185.)check(db>.5&&db<2.,"prepared EQ supports low body gently");
  else if(hz<4000.)check(db< -1&&db> -4,"prepared EQ tames only nasal or sharp band");
  else check(std::abs(db)<.3,"prepared EQ leaves top air");
 }
 // Additional vocal controls start at zero. Depth and width are independent,
 // and mid/side width of a return never lowers the vocal's direct level.
 {
  const auto neutral=vocal::roomMix(.9f,0,0,0),singing=vocal::roomMix(1,1,0,0),pause=vocal::roomMix(0,1,0,0),wide=vocal::roomMix(0,0,1,0),far=vocal::roomMix(0,0,0,.5f);
  check(neutral.direct==1&&neutral.side==1&&neutral.shortGain==1&&neutral.longGain==1&&neutral.echoGain==1,"new room controls preserve previous presets at zero");
  check(singing.direct==1&&singing.longGain<.7f&&pause.longGain>1.12f,"glue moves the return during phrases and lets it breathe in pauses");
  check(wide.direct==1&&wide.side>1.5f&&far.direct<1&&far.longGain>1&&far.direct>.9f,"depth and width are independently bounded");
  float l=.08f,r=.02f;vocal::widenWet(l,r,wide.side);
  check(std::abs((l+r)*.5f-.05f)<1e-7f&&l-r>.09f,"wider effects preserve their mono sum");
 }
 for(double rate:{44100.,48000.,96000.}){
  auto vocalEq=[&](double hz,float air,float cut){
   vocal::VocalChain ch;ch.prepare(rate);vocal::VocalParameters q;
   q.reverb=0;q.delay=0;q.air=air;q.unmud=cut;ch.setParameters(q);
   double in=0,out=0;
   for(int i=0;i<static_cast<int>(rate);++i){
    float src=.1f*std::sin(2*vocal::pi*hz*i/rate),a=src,b=src;ch.processAmbience(a,b);
    check(std::isfinite(a)&&std::abs(a)<.3f,"air and trim are stable and bounded");
    if(i>rate*.5){in+=src*src;out+=a*a;}
   }
   return 10*std::log10(out/in);
  };
  check(std::abs(vocalEq(350,0,0))<1e-5,"Air EQ comes off on all existing projects");
  check(vocalEq(12500,1,0)>2.1&&vocalEq(6900,1,0)<.25,"air shelf lifts top while protecting sibilant band");
  check(vocalEq(335,0,1)<-3&&vocalEq(2500,0,1)>-.4,"mud cut removes low mids without lowering entire vocal");
 }
 std::vector<float> source(96000);for(std::size_t i=0;i<source.size();++i)source[i]=static_cast<float>(std::sin(i*2*vocal::pi*32000/96000));auto converted=vocal::resampleBandlimited(source.data(),source.size(),96000,48000);check(converted.size()==48000,"resampling duration");double alias=0;for(std::size_t i=100;i+100<converted.size();++i)alias+=converted[i]*converted[i];check(alias/47800<.00001,"downsampling suppresses alias frequencies");
 std::cout<<"PASS: unity-gain diffuser, DSP headroom, limiter latency, EQ, four sample rates, bypass and determinism\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL: "<<e.what()<<'\n';return 1;}}
