#include <cstring>
#include "LegacyLiveState.h"
#include "Live2024Vst3Id.h"
#include "Live2024Guard.h"
#include <filesystem>
#include <fstream>
#include <sstream>
#include <iostream>
#include <stdexcept>
#include <thread>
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
 check(live2024::normalisedVst3Id("00000001000000020000000300000004")==31810,"normalised class ID words for direct loading");
 check(live2024::normalisedVst3Id("0000000100000002000000030000000a")==31816,"accept lower case FUID hex");
 check(!live2024::normalisedVst3Id("0000000100000002000000030000000G"),"reject invalid hex");
 check(!live2024::normalisedVst3Id("0"),"reject short class ID");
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
 check(live2024::allowedShell("waveshell1-vst3 10.0_x64.vst3"),"project Waves shell");
 for(auto wrong:{"waveshell2-vst3 10.0_x64.vst3","waveshell-vst3 9.7_x64.vst3","waveshell1-vst3 10.0_x86.vst3"})
     check(!live2024::allowedShell(wrong),"unrelated or wrong architecture shell rejected");
 live2024::Effect fx;
 fx.cid="56535454657374000000000000000000";
 S bank="VstW";be(bank,8,4);be(bank,1,4);be(bank,0,4);
 bank+="CcnK";be(bank,156,4);bank+="FBCh";be(bank,2,4);bank+="Test";be(bank,1,4);
 bank.append(172-bank.size(),0);be(bank,4,4);bank+="abcd";
 fx.component.assign(bank.begin(),bank.end());
 auto parsed=live2024::legacyBank(fx);
 check(parsed&&parsed->id==0x54657374&&parsed->payload.size()==4&&parsed->payload.front()=='a',"exact legacy bank route");
 fx.component[175]=7;
 check(!live2024::legacyBank(fx),"invalid legacy payload size rejected");
 fx.component[175]=4;fx.cid[6]='0';
 check(!live2024::legacyBank(fx),"mismatched legacy plugin ID rejected");
 fx.cid="56535454657374000000000000000000";fx.component.pop_back();
 check(!live2024::legacyBank(fx),"truncated legacy bank rejected");
 {
   // A plug-in crash must become a per-slot failure and every step must reach the trace file at once.
   const auto path=std::filesystem::temp_directory_path()/"live2024-guard-test.log";
   live2024::setTraceFile(path,true);
   live2024::trace("first step");live2024::trace("second step");
   std::ifstream in(path,std::ios::binary);std::stringstream text;text<<in.rdbuf();
   check(text.str().find("first step")!=std::string::npos&&text.str().find("second step")!=std::string::npos,"trace lines written");
   int ran=0;
   check(live2024::guarded([&]{++ran;})&&ran==1,"guarded call runs once");
   check(!live2024::guarded([]{throw std::runtime_error("boom");})&&live2024::lastFault().find("boom")!=std::string::npos,"C++ exception reported");
#if defined(_WIN32)
   check(!live2024::guarded([]{*static_cast<volatile int*>(nullptr)=1;})&&live2024::lastFault().find("0xC0000005")!=std::string::npos,
         "access violation inside a plug-in is caught and named");
   check(live2024::guarded([&]{++ran;})&&ran==2,"guard keeps working after a fault");
#endif
   // Each thread says what it is; a thread a plug-in made itself says nothing, and is parked instead of ending the project.
   live2024::threadTag()="ui";
   check(std::string_view(live2024::threadTag())=="ui","thread tag is set");
   bool foreignUntagged=false;
   std::thread other([&]{foreignUntagged=live2024::threadTag()==nullptr;});other.join();
   check(foreignUntagged,"a thread of someone else carries no tag");
   live2024::threadTag()=nullptr;
   live2024::setTraceFile({},false);
   std::error_code ignored;std::filesystem::remove(path,ignored);
 }
 f.pop_back();
 check(!live2024::parse(std::span(reinterpret_cast<const std::uint8_t*>(f.data()),f.size())),"truncated CPR rejected");
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
std::cout<<"PASS: CPR routing, exact state, VST3 wrapping, truncated file rejected\n";}
