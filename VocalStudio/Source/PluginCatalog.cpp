#include "PluginCatalog.h"
#include <algorithm>
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>

namespace {
juce::String u(const char* text){return juce::String::fromUTF8(text);}
}
juce::File PluginCatalog::folder(){
    return juce::File::getSpecialLocation(juce::File::userApplicationDataDirectory).getChildFile("VocalStudio").getChildFile("Rack");
}
PluginCatalog::PluginCatalog(){
    reload();
    if(count()>0)statusText=u("Đã có ")+juce::String(count())+u(" plugin trong danh sách. Bấm Quét plugin nếu mới cài thêm.");
    else statusText=u("Chưa quét plugin. Bấm Quét plugin để tìm các plugin VST3 trong máy.");
}
PluginCatalog::~PluginCatalog(){
    stopTimer();
    if(child&&child->isRunning())child->kill();
}
void PluginCatalog::reload(){
    const auto file=folder().getChildFile("plugins.xml");
    if(!file.existsAsFile())return;
    if(auto xml=juce::parseXML(file)){
        list.clear();
        list.recreateFromXml(*xml);
    }
    loadedAt=file.getLastModificationTime();
}
std::vector<juce::PluginDescription> PluginCatalog::effects() const{
    std::vector<juce::PluginDescription> out;
    for(const auto& d:list.getTypes())
        if(!d.isInstrument&&d.pluginFormatName=="VST3")out.push_back(d);
    std::sort(out.begin(),out.end(),[](const juce::PluginDescription& a,const juce::PluginDescription& b){
        const auto x=a.manufacturerName.toLowerCase(),y=b.manufacturerName.toLowerCase();
        return x==y?a.name.compareIgnoreCase(b.name)<0:x<y;
    });
    return out;
}
bool PluginCatalog::launch(){
    folder().createDirectory();
    const auto exe=juce::File::getSpecialLocation(juce::File::currentExecutableFile);
    child=std::make_unique<juce::ChildProcess>();
    juce::StringArray args;
    args.add(exe.getFullPathName());
    args.add("--scan-plugins="+juce::Uuid().toString().removeCharacters("-"));
    return child->start(args,0);
}
void PluginCatalog::scan(){
    if(running)return;
    folder().getChildFile("scan-progress.txt").deleteFile();
    restarts=0;
    if(!launch()){statusText=u("Không mở được tiến trình quét plugin.");if(changed)changed();return;}
    running=true;
    statusText=u("Đang quét plugin VST3 trong máy…");
    startTimer(700);
    if(changed)changed();
}
void PluginCatalog::stop(){
    if(child&&child->isRunning())child->kill();
    running=false;stopTimer();
    statusText=u("Đã dừng quét. Có ")+juce::String(count())+u(" plugin trong danh sách.");
    if(changed)changed();
}
void PluginCatalog::timerCallback(){
    const auto file=folder().getChildFile("plugins.xml");
    if(file.existsAsFile()&&file.getLastModificationTime()!=loadedAt)reload();
    const auto progress=folder().getChildFile("scan-progress.txt");
    juce::String now;
    if(progress.existsAsFile()){
        const auto lines=juce::StringArray::fromLines(progress.loadFileAsString());
        if(lines.size()>0&&lines[0]!="done")now=juce::File(lines[0]).getFileNameWithoutExtension()+(lines.size()>1?"  "+lines[1]+"%":juce::String());
    }
    if(child&&child->isRunning()){
        statusText=u("Đang quét: ")+juce::String(count())+u(" plugin")+(now.isNotEmpty()?" · "+now:juce::String());
        if(changed)changed();
        return;
    }
    const auto code=child?child->getExitCode():0u;
    if(code!=0&&restarts<12){
        // A plug-in took the scanner down. It is on the blacklist now: start again and it is skipped.
        ++restarts;
        if(launch()){statusText=u("Một plugin làm sập lúc quét, bỏ qua nó và quét tiếp…");if(changed)changed();return;}
    }
    running=false;stopTimer();reload();
    statusText=u("Quét xong: ")+juce::String(count())+u(" plugin hiệu ứng.")+(restarts>0?u(" Đã bỏ qua ")+juce::String(restarts)+u(" plugin bị lỗi."):juce::String());
    if(changed)changed();
}
int runPluginScan(const juce::String& token){
    if(token.length()!=32||!token.containsOnly("0123456789abcdefABCDEF"))return 1;
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    juce::ScopedJuceInitialiser_GUI gui;
    const auto dir=PluginCatalog::folder();
    dir.createDirectory();
    const auto listFile=dir.getChildFile("plugins.xml"),pedal=dir.getChildFile("scan-pedal.txt"),progress=dir.getChildFile("scan-progress.txt");
    juce::KnownPluginList list;
    if(auto xml=juce::parseXML(listFile))list.recreateFromXml(*xml);
    juce::VST3PluginFormat format;
    juce::PluginDirectoryScanner scanner(list,format,format.getDefaultLocationsToSearch(),true,pedal,true);
    const auto save=[&]{if(auto xml=list.createXml())xml->writeTo(listFile);};
    juce::String name;
    int files=0;
    while(scanner.scanNextFile(true,name)){
        ++files;
        progress.replaceWithText(name+"\n"+juce::String(int(scanner.getProgress()*100.f)));
        if(files%3==0)save();
    }
    save();
    progress.replaceWithText("done");
    return 0;
}
