#pragma once
#include <cstdint>
#include <cstddef>
namespace livebridge {
constexpr int limit=8192, capacity=8;
struct Packet { int32_t size; float input[2][limit],output[2][limit]; };
struct Channel {
    uint32_t id,length,rate,block;
    int32_t delay,editor;
    volatile long submitted,completed,stop,show,reset,ready;
    wchar_t file[1024];
    unsigned char bank[1024*1024];
    Packet packets[capacity];
};
static_assert(sizeof(long)==4 && sizeof(wchar_t)==2 && offsetof(Channel,packets)==1050672);
}
