#include <vst.h>
#include <algorithm>
#include <array>
#include <cstring>

namespace {
constexpr uint32_t uid=VST_FOURCC('T','e','s','t');
struct Unit {vst_effect_t effect{};std::array<unsigned char,4> bank{0,0,1,0};float gain=.25f;bool running=false;};
intptr_t VST_FUNCTION_INTERFACE run(vst_effect_t* e,int32_t op,int32_t index,intptr_t arg,void* p,float){
    auto& u=*static_cast<Unit*>(e->effect_internal);
    switch(op){
        case VST_EFFECT_OPCODE_DESTROY:delete &u;return 1;
        case VST_EFFECT_OPCODE_SUSPEND_RESUME:u.running=arg!=0;return 1;
        case VST_EFFECT_OPCODE_SET_CHUNK_DATA:
            if(index||arg!=4||!p)return -1;
            std::memcpy(u.bank.data(),p,4);u.gain=u.bank[2]*.25f;return 1;
        case VST_EFFECT_OPCODE_GET_CHUNK_DATA:
            if(index||!p)return 0;
            *static_cast<void**>(p)=u.bank.data();return 4;
        default:return 0;
    }
}
void VST_FUNCTION_INTERFACE process(vst_effect_t* e,const float* const* in,float** out,int32_t frames){
    auto& u=*static_cast<Unit*>(e->effect_internal);
    for(int c=0;c<2;++c)for(int n=0;n<frames;++n)out[c][n]=u.running?in[c][n]*u.gain:0.f;
}
}
extern "C" __declspec(dllexport) vst_effect_t* VST_FUNCTION_INTERFACE VSTPluginMain(vst_host_callback_t host){
    if(!host||host(nullptr,VST_HOST_OPCODE_VST_VERSION,0,0,nullptr,0)!=2400||
       host(nullptr,VST_HOST_OPCODE_CURRENT_EFFECT_ID,0,0,nullptr,0)!=uid)return nullptr;
    auto* u=new Unit;
    auto& e=u->effect;
    e.magic_number=VST_MAGICNUMBER;e.unique_id=uid;e.effect_internal=u;
    e.flags=VST_EFFECT_FLAG_CHUNKS|VST_EFFECT_FLAG_SUPPORTS_FLOAT;
    e.control=run;e.process_float=process;e.num_inputs=2;e.num_outputs=2;
    return &e;
}
