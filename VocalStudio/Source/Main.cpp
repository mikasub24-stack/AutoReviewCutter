#include "MainComponent.h"
#include "AppIcon.h"
#include "YouTubeBrowser.h"
#include "PluginCatalog.h"
#include "include/cef_app.h"
#include "include/cef_sandbox_win.h"
#include <aclapi.h>
#include <sddl.h>
#include <juce_gui_extra/juce_gui_extra.h>
namespace {
juce::Image captureVisibleWindow(juce::Component& c){
    const auto pos=c.localPointToGlobal(juce::Point<int>(0,0));const int w=c.getWidth(),h=c.getHeight();auto screen=GetDC(nullptr);auto dc=CreateCompatibleDC(screen);BITMAPINFO info{};info.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);info.bmiHeader.biWidth=w;info.bmiHeader.biHeight=-h;info.bmiHeader.biPlanes=1;info.bmiHeader.biBitCount=32;info.bmiHeader.biCompression=BI_RGB;void* pixels=nullptr;auto bitmap=CreateDIBSection(screen,&info,DIB_RGB_COLORS,&pixels,nullptr,0);auto old=SelectObject(dc,bitmap);const bool ok=BitBlt(dc,0,0,w,h,screen,pos.x,pos.y,SRCCOPY|CAPTUREBLT)!=FALSE;juce::Image image(juce::Image::ARGB,w,h,true);if(ok&&pixels){juce::Image::BitmapData target(image,juce::Image::BitmapData::writeOnly);for(int y=0;y<h;++y){auto* row=target.getLinePointer(y);memcpy(row,static_cast<unsigned char*>(pixels)+y*w*4,w*4);for(int x=0;x<w;++x)row[x*4+3]=255;}}SelectObject(dc,old);DeleteObject(bitmap);DeleteDC(dc);ReleaseDC(nullptr,screen);return ok?image:c.createComponentSnapshot(c.getLocalBounds());
}
}
int runStudioSelfTests(const juce::String& commandLine);
class VocalStudioApplication final : public juce::JUCEApplication {
public:
    const juce::String getApplicationName() override {return "VocalStudio";}
    const juce::String getApplicationVersion() override {return "1.6.0";}
    bool moreThanOneInstanceAllowed() override {return false;}
    void initialise(const juce::String& commandLine) override {
        juce::File::getCurrentWorkingDirectory().getChildFile("BrowserStartup.log").appendText("JUCE initialise\n");
        if(commandLine.contains("--self-test")){const int code=runStudioSelfTests(commandLine);setApplicationReturnValue(code);quit();return;}
        const auto probeArgs=juce::StringArray::fromTokens(commandLine,true);
        const int pluginProbe=probeArgs.indexOf("--v3-plugin-probe");
        if(pluginProbe>=0){
            if(pluginProbe+1>=probeArgs.size()){setApplicationReturnValue(2);quit();return;}
            StudioEngine engine;
            engine.prepareForTest();
            const auto result=engine.loadVocalRack();
            auto* data=new juce::DynamicObject();
            data->setProperty("result",result);
            data->setProperty("colorEqVerified",engine.vendorColorEqActive());
            data->setProperty("compressorVerified",engine.vendorCompressorActive());
            data->setProperty("deEsserVerified",engine.vendorDeEsserActive());
            const auto report=juce::File(probeArgs[pluginProbe+1].unquoted());
            const bool saved=report.replaceWithText(juce::JSON::toString(juce::var(data)));
            setApplicationReturnValue(!saved?2:engine.vendorColorEqActive()?0:3);
            quit();return;
        }
        window=std::make_unique<Window>();
        juce::File::getCurrentWorkingDirectory().getChildFile("BrowserStartup.log").appendText("Window ready\n");
        if(commandLine.contains("--demo")){window->main->loadDemo();window->main->showQuickMode(false);}
        if(commandLine.contains("--browser-probe")){juce::Timer::callAfterDelay(4000,[this,four=commandLine.contains("--test-select-v4")]{if(window)window->main->startBrowserProbe(four);});juce::Timer::callAfterDelay(11000,[this]{if(!window)return;auto* main=window->main;const auto frames=main->browserCaptured();const auto stats=main->engine.liveMusic->statistics();auto report=juce::File::getCurrentWorkingDirectory().getChildFile("BrowserSelfTest.json");auto* obj=new juce::DynamicObject;const auto live=main->engine.liveParameters();
        obj->setProperty("liveV3",live.v3Color);
        obj->setProperty("selectedVoice",live.liveV4?4:3);
        obj->setProperty("v3Reverb",main->engine.v3Room.reverb.load());
        obj->setProperty("v4Reverb",main->engine.v4Room.reverb.load());
        obj->setProperty("gainDb",live.inputDb);
        obj->setProperty("monitorDb",main->engine.monitorVocalDb.load());
        obj->setProperty("reverb",live.reverb);
        obj->setProperty("delay",live.delay);
        obj->setProperty("decay",live.decaySeconds);
        obj->setProperty("legacyNoise",main->engine.noiseReduction.load());
        obj->setProperty("levelVst",main->engine.liveVstReady.load());
        obj->setProperty("activeRack",main->engine.vendorColorEqActive()||main->engine.vendorCompressorActive()||main->engine.vendorDeEsserActive());
        obj->setProperty("capturedFrames",static_cast<juce::int64>(frames));obj->setProperty("processedFrames",static_cast<juce::int64>(stats.outputFrames));obj->setProperty("inputFrames",static_cast<juce::int64>(stats.inputFrames));obj->setProperty("sandboxEnabled",true);obj->setProperty("capturePeak",main->browserPeak());obj->setProperty("passed",frames>48000&&stats.inputFrames>48000&&main->browserPeak()>.01f);report.replaceWithText(juce::JSON::toString(juce::var(obj)));setApplicationReturnValue(frames>48000&&stats.inputFrames>48000&&main->browserPeak()>.01f?0:1);quit();});}
        const auto args=juce::StringArray::fromTokens(commandLine,true);const int shot=args.indexOf("--screenshot");
        if(shot>=0&&shot+1<args.size()){const auto file=juce::File(args[shot+1].unquoted());juce::Timer::callAfterDelay(5000,[this,file]{if(!window)return;auto image=captureVisibleWindow(*window->main);file.getParentDirectory().createDirectory();auto stream=file.createOutputStream();if(stream){juce::JPEGImageFormat format;format.setQuality(.9f);format.writeImageToStream(image,*stream);}window->main->saveToolScreenshots(file.getParentDirectory());window.reset();quit();});}
    }
    void shutdown() override {window.reset();}
    void systemRequestedQuit() override {if(window)window->main->prepareToClose([this]{quit();});else quit();}
    void anotherInstanceStarted(const juce::String&) override {if(window){window->setVisible(true);window->toFront(true);}}
private:
    class Window final : public juce::DocumentWindow {
    public:
        Window():DocumentWindow(juce::String::fromUTF8("Vocal Studio 1.6.0 · V3 / HÁT LIVE"),juce::Colour(0xff10151e),DocumentWindow::allButtons){setUsingNativeTitleBar(true);main=new StudioMain();setContentOwned(main,true);setResizable(true,true);setResizeLimits(1000,620,2560,1600);const auto* display=juce::Desktop::getInstance().getDisplays().getPrimaryDisplay();const auto area=display?display->userArea:juce::Rectangle<int>(0,0,1360,950);centreWithSize(juce::jmin(getWidth(),area.getWidth()-30),juce::jmin(getHeight(),area.getHeight()-50));setVisible(true);applyAppIcon();main->grabKeyboardFocus();}
        void closeButtonPressed() override {juce::JUCEApplication::getInstance()->systemRequestedQuit();}
        // Title bar and taskbar icon (the executable carries the same icon for Explorer and shortcuts).
        void applyAppIcon(){
            const auto icon=juce::ImageFileFormat::loadFrom(kAppIconPng,sizeof(kAppIconPng));
            if(!icon.isValid())return;
            setIcon(icon);
            if(auto* peer=getPeer())peer->setIcon(icon);
        }
        StudioMain* main=nullptr;
    };
    std::unique_ptr<Window> window;
};

namespace {
// Grant only read/execute on this application's runtime folder to Chromium's
// restricted package SID. Portable ZIP extraction does not preserve build ACLs.
bool allowSandboxRuntimeRead(){
    const auto folderName=juce::File::getSpecialLocation(juce::File::currentExecutableFile).getParentDirectory().getFullPathName();const auto folder=folderName.toWideCharPointer();
    PACL oldAcl=nullptr,newAcl=nullptr;PSECURITY_DESCRIPTOR descriptor=nullptr;PSID sid=nullptr;
    if(GetNamedSecurityInfoW(const_cast<wchar_t*>(folder),SE_FILE_OBJECT,DACL_SECURITY_INFORMATION,nullptr,nullptr,&oldAcl,nullptr,&descriptor)!=ERROR_SUCCESS)return false;
    bool ok=false;if(ConvertStringSidToSidW(L"S-1-15-2-2",&sid)){EXPLICIT_ACCESSW entry{};entry.grfAccessPermissions=GENERIC_READ|GENERIC_EXECUTE;entry.grfAccessMode=GRANT_ACCESS;entry.grfInheritance=SUB_CONTAINERS_AND_OBJECTS_INHERIT;entry.Trustee.TrusteeForm=TRUSTEE_IS_SID;entry.Trustee.ptstrName=static_cast<LPWSTR>(sid);if(SetEntriesInAclW(1,&entry,oldAcl,&newAcl)==ERROR_SUCCESS)ok=SetNamedSecurityInfoW(const_cast<wchar_t*>(folder),SE_FILE_OBJECT,DACL_SECURITY_INFORMATION,nullptr,nullptr,newAcl,nullptr)==ERROR_SUCCESS;}
    if(newAcl)LocalFree(newAcl);if(sid)LocalFree(sid);if(descriptor)LocalFree(descriptor);return ok;
}
}
// Chromium subprocesses run before JUCE's application/single-instance setup.
CEF_BOOTSTRAP_EXPORT int RunWinMain(HINSTANCE instance,LPWSTR commandLine,int,void* sandbox,cef_version_info_t*){
    const auto processArgs=juce::StringArray::fromTokens(juce::String(GetCommandLineW()),true);
    const auto cmd=processArgs.size()==2?processArgs[1].unquoted():juce::String{};
    if(cmd=="--check-live-project"){
        juce::ScopedJuceInitialiser_GUI gui;
        const auto dir=juce::File::getSpecialLocation(juce::File::userApplicationDataDirectory).getChildFile("VocalStudio/Presets");
        const auto file=dir.getChildFile("HAT-LIVE-2024.cpr");
        if(!file.existsAsFile())return 2;
        const auto report=dir.getChildFile("ProjectCheck.log");
        ProjectHost host;
        if(!host.start(file,48000,256))return 3;
        juce::String previous;
        for(int i=0;i<3000;++i){
            auto state=host.poll();
            auto line=state.title+"\n"+state.detail;
            if(line!=previous){report.replaceWithText(line);previous=line;}
            if(!state.loading){
                if(!state.active)return 4;
                juce::AudioBuffer<float> beat(2,256),out(2,256);
                beat.clear();float source[256]{};
                for(int block=0;block<180;++block){
                    for(int k=0;k<256;++k)source[k]=float(.08*std::sin((block*256+k)*0.032));
                    out.clear();host.render(source,true,1.f,.8f,beat,out.getArrayOfWritePointers(),2,256);
                    juce::Thread::sleep(7);
                    if(!host.ready())break;
                }
                state=host.poll();
                report.replaceWithText(state.title+"\n"+state.detail+"\nMic peak "+juce::String(host.micPeak.load(),6)
                    +"  FX peak "+juce::String(host.fxPeak.load(),6)+"  Mix peak "+juce::String(host.mixPeak.load(),6));
                return state.active?0:5;
            }
            juce::Thread::sleep(60);
        }
        return 6;
    }
    if(cmd.startsWith("--project-host="))
        return runProjectHost(cmd.fromFirstOccurrenceOf("=",false,false));
    if(cmd.startsWith("--scan-plugins="))
        return runPluginScan(cmd.fromFirstOccurrenceOf("=",false,false));
    const auto trace=juce::File::getCurrentWorkingDirectory().getChildFile("BrowserStartup.log");if(!juce::String(commandLine).contains("--type="))trace.appendText("Bootstrap main\n");
    CefMainArgs args(instance);const int child=CefExecuteProcess(args,nullptr,sandbox);if(child>=0)return child;
    const bool tests=juce::String(commandLine).contains("--self-test");bool initialized=false;
    if(!tests){trace.appendText("CEF initialize\n");allowSandboxRuntimeRead();CefSettings settings;settings.multi_threaded_message_loop=true;settings.log_severity=LOGSEVERITY_INFO;CefString(&settings.log_file)=juce::File::getCurrentWorkingDirectory().getChildFile("BrowserRuntime.log").getFullPathName().toStdString();
        const auto cache=juce::File::getSpecialLocation(juce::File::userApplicationDataDirectory).getChildFile("VocalStudio/YouTubeCache");cache.createDirectory();CefString(&settings.root_cache_path)=cache.getFullPathName().toStdString();CefString(&settings.cache_path)=cache.getChildFile("Profile").getFullPathName().toStdString();
        if(!sandbox)return 2;if(!CefInitialize(args,settings,nullptr,sandbox)){trace.appendText("CEF initialization failed: "+juce::String(CefGetExitCode())+"\n");return CefGetExitCode();}trace.appendText("CEF ready\n");initialized=true;}
    juce::JUCEApplicationBase::createInstance=[]()->juce::JUCEApplicationBase*{return new VocalStudioApplication();};
    const int result=juce::JUCEApplicationBase::main();if(initialized)CefShutdown();return result;
}
