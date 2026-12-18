#include "MainComponent.h"
namespace {juce::String u(const char* s){return juce::String::fromUTF8(s);}}
class TuneFixPanel final : public juce::Component,private juce::Timer {
    StudioMain& owner;juce::Label title,help;juce::TextEditor report;juce::TextButton apply,editor,setup;
public:
    explicit TuneFixPanel(StudioMain& main):owner(main){
        for(juce::Component* c:std::initializer_list<juce::Component*>{&title,&help,&report,&apply,&editor,&setup})addAndMakeVisible(c);
        title.setText(u("FIX MÉO AUTO-TUNE · CHỈ KEY / SCALE"),juce::dontSendNotification);title.setFont(juce::Font(22,juce::Font::bold));
        help.setText(u("Gửi lại Key/Scale của bài sang Auto-Tune. Không đổi Retune, Humanize, Flex-Tune hay Formant.\nNếu chưa chắc tone, quay lại màn hình hát để dò nhạc hoặc chọn tay."),juce::dontSendNotification);
        apply.setButtonText(u("Gửi lại Key / Scale"));editor.setButtonText(u("Mở Antares"));setup.setButtonText(u("Ghép Key/Scale / FX"));
        apply.onClick=[this]{if(!owner.canEdit())return;const auto r=owner.engine.fixTuneArtifacts();owner.status(r.wasOk()?u("Đã gửi lại Key/Scale."):r.getErrorMessage());if(r.wasOk())owner.save();timerCallback();};
        editor.onClick=[this]{owner.openAntaresEditor();};setup.onClick=[this]{owner.showVocalTools();};
        report.setMultiLine(true);report.setReadOnly(true);report.setScrollbarsShown(true);setSize(850,600);timerCallback();startTimerHz(5);
    }
    ~TuneFixPanel() override{stopTimer();}
    void paint(juce::Graphics& g) override{g.fillAll(juce::Colour(0xff10151e));}
    void resized() override{const int w=getWidth();title.setBounds(20,14,w-40,36);help.setBounds(20,57,w-40,64);apply.setBounds(20,137,260,36);editor.setBounds(535,137,w-555,36);setup.setBounds(20,187,260,32);report.setBounds(20,236,w-40,getHeight()-256);}
    void timerCallback() override{
        auto& e=owner.engine;const bool editable=owner.canEdit()&&!e.isEqListening();apply.setEnabled(editable&&e.songTonic>=0);editor.setEnabled(!owner.isBusy()&&e.pluginInstance()!=nullptr);setup.setEnabled(!owner.isBusy());
        juce::String text=e.pluginName()+"\n"+e.toneLinkStatus+"\n\n";
        text+=e.songTonic>=0?u("Tone đang gửi: ")+juce::String(vocal::noteName(60+e.songTonic))+(e.songMinor?" minor":" major"):u("Chưa có tone bài rõ; chờ dò hoặc chọn tay trên màn hình hát.");
        text+=u("\n\nFix méo chỉ gửi hai tham số Key/Scale. Không thay đổi cách kéo nốt.\n");
        text+=e.tuneFixStatus;
        if(e.inputClipped.load())text+=u("\n\nMIC CLIP: giảm gain trên sound card. Fix Auto-Tune không cứu overload đầu vào.");
        if(report.getText()!=text)report.setText(text,false);
    }
};
juce::Component* createTuneFixPanel(StudioMain& owner){return new TuneFixPanel(owner);}
