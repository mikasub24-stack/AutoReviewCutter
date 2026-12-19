#include "VoiceTone.h"
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <random>
#include <stdexcept>
static void check(bool ok,const char* what){if(!ok)throw std::runtime_error(what);}
static double tone(const std::vector<float>& x,double hz,double rate,std::size_t from){
    double re=0,im=0;for(std::size_t i=from;i<x.size();++i){re+=x[i]*std::cos(2*vocal::pi*hz*i/rate);im+=x[i]*std::sin(2*vocal::pi*hz*i/rate);}
    return std::sqrt(re*re+im*im);
}
int main(){try{
    for(double rate:{44100.,48000.,96000.}){
        {   // All controls at zero: bit-exact bypass.
            vocal::VoiceTone t;t.prepare(rate);t.setTarget({});
            std::mt19937 g(3);std::normal_distribution<float> n(0,.1f);
            for(int i=0;i<int(rate);++i){const float a=n(g),b=n(g);float l=a,r=b;t.process(l,r);check(l==a&&r==b,"zero bypass");}
        }
        {   // Natural preset: avoid both honk and harsh presence; preserve phone loudness.
            // Measured without the doubler, whose copies comb-filter pure tones.
            auto colour=vocal::proVoiceTone();colour.doubled=0;
            vocal::VoiceTone t;t.prepare(rate);t.setTarget(colour);
            std::vector<float> in,out;const int n=int(rate*4);
            for(int i=0;i<n;++i){
                const float x=.08f*float(std::sin(2*vocal::pi*150*i/rate))+.02f*float(std::sin(2*vocal::pi*3200*i/rate));
                float l=x,r=x;t.process(l,r);check(std::isfinite(l)&&std::isfinite(r),"finite");in.push_back(x);out.push_back(.5f*(l+r));
            }
            const auto from=std::size_t(rate*2.5);
            const double before=20*std::log10(tone(in,3200,rate,from)/tone(in,150,rate,from));
            const double after=20*std::log10(tone(out,3200,rate,from)/tone(out,150,rate,from));
            check(std::abs(after-before)<2.0,"natural preset must not hollow out the body or overboost presence");
            double pi=0,po=0;for(std::size_t i=from;i<in.size();++i){pi+=in[i]*in[i];po+=out[i]*out[i];}
            check(std::abs(10*std::log10(po/pi))<2.5,"loudness held");
        }
        {   // Giọng đôi widens: the copies make left and right differ, centre stays.
            vocal::VoiceTone t;t.prepare(rate);t.setTarget({0,0,0,0,0,0,1});
            double side=0,mid=0;
            for(int i=0;i<int(rate*2);++i){float l=.1f*float(std::sin(2*vocal::pi*220*i/rate)+.5*std::sin(2*vocal::pi*1330*i/rate)),r=l;t.process(l,r);
                check(std::isfinite(l)&&std::isfinite(r),"double finite");if(i>rate){side+=(l-r)*(l-r);mid+=(l+r)*(l+r);}}
            check(side>.05*mid&&side<mid,"doubled width");
        }
        {   // Extremes and bad input stay finite and bounded.
            vocal::VoiceTone t;t.prepare(rate);t.setTarget({-99,99,99,99,9,9,9});
            for(int i=0;i<int(rate*2);++i){
                float l=i%5000==0?std::numeric_limits<float>::quiet_NaN():.5f*float(std::sin(2*vocal::pi*3000*i/rate)),r=l;
                t.process(l,r);check(std::isfinite(l)&&std::isfinite(r)&&std::abs(l)<8,"bounded extremes");
            }
            const auto c=t.current();check(c.frontDb<=12.01f&&c.lowDb>=-12.01f&&c.smooth<=1.f,"clamped settings");
        }
        {   // Turning colour off returns to an exact bypass once it has glided out.
            vocal::VoiceTone t;t.prepare(rate);t.setTarget(vocal::proVoiceTone());
            for(int i=0;i<int(rate);++i){float l=.1f,r=.1f;t.process(l,r);}
            t.setTarget({});
            for(int i=0;i<int(rate*2);++i){float l=.1f,r=.1f;t.process(l,r);}
            float l=.25f,r=-.25f;t.process(l,r);check(l==.25f&&r==-.25f,"glide back to bypass");
        }
    }
    std::cout<<"PASS: voice colour bypass, presence vs boom, loudness hold, doubler width, bounds, glide-out at three rates\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL: "<<e.what()<<"\n";return 1;}}
