#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include <functional>
#include <memory>
#include <vector>

// The plug-ins installed on this computer, found the way a DAW does it: a separate process opens every VST3 file and writes what it
// found to a list; a plug-in that crashes while being scanned is put on a blacklist and the scan carries on without it.
// The list is kept between runs, so the menu is there at once next time.
class PluginCatalog final:private juce::Timer {
public:
    PluginCatalog();
    ~PluginCatalog() override;
    static juce::File folder();                 // %APPDATA%\VocalStudio\Rack
    void scan();                                // starts (or restarts) the scan; harmless while one is running
    void stop();
    bool scanning() const noexcept{return running;}
    juce::String status() const{return statusText;}
    // Effects only (no instruments), sorted by maker and then name.
    std::vector<juce::PluginDescription> effects() const;
    int count() const{return int(effects().size());}
    std::function<void()> changed;
private:
    void timerCallback() override;
    void reload();
    bool launch();
    juce::KnownPluginList list;
    std::unique_ptr<juce::ChildProcess> child;
    bool running=false;
    int restarts=0;
    juce::String statusText;
    juce::Time loadedAt;
};
// The scanning process: `VocalStudio.exe --scan-plugins=<32 hex digits>`.
int runPluginScan(const juce::String& token);
