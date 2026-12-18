#include "MainComponent.h"
namespace {
juce::String u(const char* s){return juce::String::fromUTF8(s);}
struct BandUi {vocal::EqBand id;const char* name;const char* unit;int low,high;double step;bool percent;};
constexpr BandUi bands[]={
    {vocal::EqBand::lowCut,"Lọc ù dưới"," Hz",40,180,1,false},
    {vocal::EqBand::body,"Thân giọng · 240 Hz"," dB",-8,6,.1,false},
    {vocal::EqBand::clarity,"Độ rõ / chua · 3,2 kHz"," dB",-6,8,.1,false},
    {vocal::EqBand::tame,"Dịu gắt"," %",0,100,1,true},
    {vocal::EqBand::sibilance,"Giảm xì (de-esser)"," %",0,100,1,true}
};
double value(const vocal::EqSettings& eq,int i){
    const double all[]={eq.highPass,eq.warmth,eq.presence,eq.deharsh*100,eq.deEss*100};
    return all[i];
}
}
class AutoEqPanel final : public juce::Component,private juce::Timer {
    StudioMain& owner;
    juce::Label title,help;juce::TextEditor report;
    juce::TextButton record,analyse,a,b,save,restore,load,cancel,listen,manual;
    std::array<juce::Slider,5> sliders;
    std::array<juce::Label,5> names,baseline;
public:
    explicit AutoEqPanel(StudioMain& main):owner(main){
        for(juce::Component* c:std::initializer_list<juce::Component*>{&title,&help,&report,&record,&analyse,&a,&b,&save,&restore,&load,&cancel,&listen,&manual})addAndMakeVisible(c);
        title.setText(u("EQ RIÊNG CHO GIỌNG BẠN"),juce::dontSendNotification);
        title.setFont(juce::Font(21,juce::Font::bold));
        help.setText(u("Thu giọng mộc để lấy đề xuất, hoặc bấm Chỉnh EQ tay. Kéo dải trong B rồi nghe A/B trước khi lưu. UPod Pro: Mixing OFF, Mic with DSP OFF."),juce::dontSendNotification);
        report.setMultiLine(true);report.setReadOnly(true);report.setScrollbarsShown(true);
        auto button=[](juce::TextButton& target,const char* text,std::function<void()> callback){target.setButtonText(u(text));target.onClick=std::move(callback);};
        button(record,"Thu bài để cân EQ",[this]{owner.recordAutoEq();});button(analyse,"Phân tích vocal đã chọn",[this]{owner.analyseAutoEq();});
        button(a,"A · EQ trước",[this]{owner.previewAutoEq(false);});button(b,"B · EQ đang chỉnh",[this]{owner.previewAutoEq(true);});
        button(save,"Lưu B làm EQ riêng",[this]{owner.saveAutoEq();});button(restore,"Về EQ đang lưu",[this]{owner.cancelAutoEq();});
        button(load,"Dùng EQ đã lưu",[this]{owner.loadAutoEq();});button(listen,"Nghe bản thu A/B",[this]{owner.listenAutoEq();});
        button(cancel,"Hủy phân tích",[this]{owner.cancelToolsWork();});button(manual,"Chỉnh EQ tay",[this]{owner.beginManualEq();});
        for(int i=0;i<5;++i){
            auto& s=sliders[i];addAndMakeVisible(s);addAndMakeVisible(names[i]);addAndMakeVisible(baseline[i]);
            names[i].setText(u(bands[i].name),juce::dontSendNotification);
            s.setRange(bands[i].low,bands[i].high,bands[i].step);
            s.setSliderStyle(juce::Slider::LinearHorizontal);s.setTextBoxStyle(juce::Slider::TextBoxRight,false,84,24);
            s.setTextValueSuffix(u(bands[i].unit));
            s.onValueChange=[this,i]{owner.editAutoEqBand(bands[i].id,static_cast<float>(sliders[i].getValue()/(bands[i].percent?100:1)));};
        }
        setSize(840,720);startTimerHz(8);timerCallback();
    }
    ~AutoEqPanel() override{stopTimer();}
    void paint(juce::Graphics& g) override{g.fillAll(juce::Colour(0xff10151e));}
    void resized() override{
        const int w=getWidth();title.setBounds(20,14,w-40,35);help.setBounds(20,51,w-40,58);
        auto top=juce::Rectangle<int>(20,115,w-40,34);auto middle=juce::Rectangle<int>(20,159,w-40,34);
        for(auto* control:{&record,&analyse,&load,&manual})control->setBounds(top.removeFromLeft((w-40)/4).reduced(4,0));
        for(auto* control:{&a,&b,&save,&restore})control->setBounds(middle.removeFromLeft((w-40)/4).reduced(4,0));
        for(int i=0;i<5;++i){const int y=211+i*38;names[i].setBounds(22,y,228,30);baseline[i].setBounds(252,y,105,30);sliders[i].setBounds(365,y,w-385,30);}
        report.setBounds(20,415,w-40,getHeight()-474);cancel.setBounds(20,getHeight()-48,180,30);listen.setBounds(215,getHeight()-48,220,30);
    }
    void timerCallback() override{
        const bool busy=owner.isBusy(),recording=owner.engine.isRecording(),valid=owner.canEditAutoEqCandidate();
        record.setEnabled(!busy&&(!recording||owner.eqRecording));record.setButtonText(owner.eqRecording?u("Dừng thu → Phân tích"):u("Thu bài để cân EQ"));
        analyse.setEnabled(owner.canEdit()&&owner.selected>=0);manual.setEnabled(!busy&&!recording);
        a.setButtonText(owner.eqPreview&&!owner.eqPreviewB?u("A · ĐANG NGHE"):u("A · EQ trước"));
        b.setButtonText(owner.eqPreview&&owner.eqPreviewB?u("B · ĐANG NGHE THỬ"):u("B · EQ đang chỉnh"));
        a.setEnabled(valid);b.setEnabled(valid);save.setEnabled(valid);restore.setEnabled(!busy&&owner.eqPreview);
        load.setEnabled(!busy&&!recording);cancel.setEnabled(busy);listen.setEnabled(!busy&&!recording);
        listen.setButtonText(owner.engine.isEqListening()?u("Dừng nghe bản thu"):u("Nghe bản thu A/B"));
        const auto before=owner.eqBaseline();const auto& after=owner.eqSuggestion.suggested;
        for(int i=0;i<5;++i){
            auto& s=sliders[i];s.setEnabled(valid);
            if(valid&&!s.isMouseButtonDown())s.setValue(value(after,i),juce::dontSendNotification);
            baseline[i].setText(valid?"A: "+juce::String(value(before,i),bands[i].step==1?0:1)+u(bands[i].unit):juce::String{},juce::dontSendNotification);
        }
        auto text=owner.eqStatus.isEmpty()?u("Các thanh là B. Với dải dB, số âm là cắt, dương là nâng. Không chỉnh gain mic hoặc Key/Scale ở đây. Chưa thay EQ; đóng cửa sổ bỏ bản nghe thử chưa lưu."):owner.eqStatus;
        if(busy)text+=u("\n\nĐang xử lý: ")+juce::String(owner.toolsProgress()*100,0)+"%";
        if(report.getText()!=text)report.setText(text,false);
    }
};
juce::Component* createAutoEqPanel(StudioMain& owner){return new AutoEqPanel(owner);}
