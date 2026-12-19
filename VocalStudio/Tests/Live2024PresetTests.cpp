#include <cstring>
#include "Live2024Preset.h"
#include <iostream>
#include <stdexcept>
using S=std::string;
using SV=std::string_view;
using namespace std::literals;
static void check(bool ok,const char* m){if(!ok)throw std::runtime_error(m);}
static void be(S& s,std::uint64_t u,int n){for(int i=n-1;i>=0;--i)s.push_back(char(u>>(i*8)));}
static void str(S& s,SV tag,SV x){s+=tag;s.append("\0\0\x08"sv);be(s,x.size()+1,4);s+=x;s.push_back(0);}
static void state(S& s,SV tag,SV bytes){s+=tag;s.append("\0\0\x02\0\x07"sv);be(s,bytes.size(),4);s+=bytes;}
static void level(S& s,double x){s.append("AnchorValue\0\0\x04"sv);be(s,std::bit_cast<std::uint64_t>(x),8);}
static void size(S& s){S n;be(n,s.size()-12,4);s.replace(4,4,n);}
int main(){try{
 S f="RIFF0000NUNDROOT";
 for(std::size_t i=0;i<live2024::layout.size();++i){
    if(i==0||i==2||i==4||i==6||i==9||i==18)level(f,i==9?-1.0:0.0);
    f.append("VstCtrlInternalEffect\0"sv);
    str(f,"Plugin Name",live2024::layout[i].name);
    state(f,"audioComponent","saved-state");
    state(f,"editController",i%2?"control":"");
    str(f,"IDString","0123456789ABCDEF0123456789ABCDEF-0");
    if(i==17){
      f.append("SendFolder\0"sv);
      for(int j=0;j<3;++j){
        f.append("\x03On\0\0\x01"sv);be(f,1,8);level(f,-9.0-j);
        f.append("Output\0"sv);f.append("Value\0\0\x01"sv);be(f,28+j*3,8);
      }
    }
 }
 size(f);
 auto p=live2024::parse(std::span(reinterpret_cast<const std::uint8_t*>(f.data()),f.size()));
 check(p&&p->effects.size()==20&&p->micDb==-1.0&&p->micSendDb[2]==-11.,"exact layout and gains");
 auto preset=live2024::preset(p->effects[13]);check(preset.size()>100&&!std::memcmp(preset.data(),"VST3",4),"native preset");
 f.pop_back();
 check(!live2024::parse(std::span(reinterpret_cast<const std::uint8_t*>(f.data()),f.size())),"truncated CPR rejected");
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
std::cout<<"PASS: CPR routing, exact state, VST3 wrapping, truncated file rejected\n";}