#pragma once
#include <memory>
namespace vocal {
// Stereo-only wet sends; all sample buffers belong to the host. Third-party
// implementation types stay in the .cpp to avoid linkage across translation units.
class OpenStudioRoom {
public:
    OpenStudioRoom();
    ~OpenStudioRoom();
    OpenStudioRoom(const OpenStudioRoom&)=delete;
    OpenStudioRoom& operator=(const OpenStudioRoom&)=delete;
    bool prepare(double rate,int block);
    bool isReady() const noexcept;
    void reset();
    void process(const float* const* input,float* const* shortReturn,float* const* longReturn,int size,double longSeconds);
private:
    struct Impl;
    std::unique_ptr<Impl> impl;
};
}
