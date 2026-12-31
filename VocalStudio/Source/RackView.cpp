#include "RackView.h"
#include <algorithm>
#include <array>
#include <cmath>

namespace {
juce::String u(const char* s){return juce::String::fromUTF8(s);}
constexpr int rowHeight=40,trackHeight=62;
const juce::Colour backdrop{0xff11151c},panel{0xff171c26},panelEdge{0xff262d3b},ink{0xffe8ecf3},dim{0xff8b95a7},accent{0xff3ddc97};
// The name shown for an insert: a project slot is "MIC 1 · Auto-Tune Pro", only the plug-in's own name is wanted.
juce::String shown(const ProjectHost::InsertRow& r){
    const int dot=r.name.indexOf(" · ");
    return r.id<20&&dot>0?r.name.substring(dot+3):r.name;
}
void drawPower(juce::Graphics& g,juce::Rectangle<float> r,bool on,juce::Colour on_colour){
    g.setColour(on?on_colour:juce::Colour(0xff3a4252));
    g.fillEllipse(r);
    g.setColour(on?juce::Colour(0xff0d1117):dim);
    const auto c=r.getCentre();const float rad=r.getWidth()*.27f;
    juce::Path ring;
    ring.addCentredArc(c.x,c.y,rad,rad,0.f,.55f,juce::MathConstants<float>::twoPi-.55f,true);
    g.strokePath(ring,juce::PathStrokeType(1.8f));
    g.drawLine(c.x,c.y-rad-.5f,c.x,c.y-.5f,1.8f);
}
void drawArrow(juce::Graphics& g,juce::Rectangle<float> r,bool upward,bool enabled){
    juce::Path p;
    const auto c=r.getCentre();const float w=r.getWidth()*.28f,h=r.getHeight()*.2f;
    if(upward)p.addTriangle(c.x-w,c.y+h,c.x+w,c.y+h,c.x,c.y-h);else p.addTriangle(c.x-w,c.y-h,c.x+w,c.y-h,c.x,c.y+h);
    g.setColour(enabled?ink:juce::Colour(0xff4a5365));
    g.fillPath(p);
}
void drawCross(juce::Graphics& g,juce::Rectangle<float> r){
    const auto c=r.getCentre();const float d=r.getWidth()*.2f;
    g.setColour(juce::Colour(0xffe5697b));
    g.drawLine(c.x-d,c.y-d,c.x+d,c.y+d,2.f);g.drawLine(c.x-d,c.y+d,c.x+d,c.y-d,2.f);
}
}
juce::Colour RackView::colourOf(int bus){
    static const juce::uint32 c[RackController::busTotal]={0xffe85d8c,0xff5aa9ff,0xff9b86f3,0xff44cdb2,0xfff1b44c,0xffa3adbd};
    return juce::Colour(c[std::clamp(bus,0,RackController::busTotal-1)]);
}
RackView::RackView(RackController& c,StudioEngine& e):controller(c),engine(e){
    for(auto* b:{&scanButton,&saveButton,&forgetButton,&addButton})addAndMakeVisible(b);
    scanButton.setButtonText(u("Quét plugin"));
    saveButton.setButtonText(u("Lưu rack"));
    forgetButton.setButtonText(u("Xóa rack đã lưu"));
    addButton.setButtonText(u("+  Thêm plugin…"));
    scanButton.onClick=[this]{if(controller.catalog.scanning())controller.catalog.stop();else controller.catalog.scan();};
    saveButton.onClick=[this]{controller.save();};
    forgetButton.onClick=[this]{controller.forget();};
    addButton.onClick=[this]{showAddMenu();};
    for(auto* s:{&vocalFader,&beatFader}){
        addAndMakeVisible(*s);
        s->setSliderStyle(juce::Slider::LinearVertical);
        s->setTextBoxStyle(juce::Slider::NoTextBox,false,0,0);
        s->setColour(juce::Slider::trackColourId,juce::Colour(0xff4a5568));
        s->setColour(juce::Slider::backgroundColourId,juce::Colour(0xff0d1117));
    }
    vocalFader.setRange(-6.0,6.0,.1);vocalFader.setColour(juce::Slider::thumbColourId,colourOf(0));
    beatFader.setRange(0.0,1.5,.01);beatFader.setColour(juce::Slider::thumbColourId,colourOf(1));
    vocalFader.setValue(engine.referenceVocalDb.load(),juce::dontSendNotification);
    beatFader.setValue(engine.referenceBeatBalance.load(),juce::dontSendNotification);
    vocalFader.onValueChange=[this]{if(setVocalDb)setVocalDb(vocalFader.getValue());else engine.referenceVocalDb=float(vocalFader.getValue());};
    beatFader.onValueChange=[this]{if(setBeat)setBeat(beatFader.getValue());else engine.referenceBeatBalance=float(beatFader.getValue());};
    controller.catalog.changed=[safe=juce::Component::SafePointer<RackView>(this)]{if(safe)safe->repaint();};
    controller.changed=[safe=juce::Component::SafePointer<RackView>(this)]{if(safe)safe->repaint();};
    startTimerHz(30);
}
RackView::~RackView(){
    stopTimer();
    controller.catalog.changed=nullptr;controller.changed=nullptr;
}
std::vector<ProjectHost::InsertRow> RackView::inBus(int bus) const{
    std::vector<ProjectHost::InsertRow> list;
    for(const auto& r:cache)if(r.bus==bus)list.push_back(r);
    return list;
}
void RackView::resized(){
    auto area=getLocalBounds();
    header=area.removeFromTop(54);
    hint=area.removeFromBottom(26);
    mixer=area.removeFromBottom(250);
    tracks=area.removeFromLeft(268);
    inspector=area;
    auto bar=header.reduced(12,12);
    bar.removeFromLeft(210);
    forgetButton.setBounds(bar.removeFromRight(130));bar.removeFromRight(8);
    saveButton.setBounds(bar.removeFromRight(86));bar.removeFromRight(8);
    scanButton.setBounds(bar.removeFromRight(110));
    addButton.setBounds(inspector.getX()+16,inspector.getBottom()-50,190,34);
    const int strip=mixer.getWidth()/RackController::busTotal;
    const auto fader=[&](juce::Slider& s,int index){
        s.setBounds(mixer.getX()+index*strip+strip/2-34,mixer.getY()+84,22,128);
    };
    fader(vocalFader,0);fader(beatFader,1);
}
juce::Rectangle<int> RackView::rowRect(int index) const{
    return {inspector.getX()+12,inspector.getY()+76+index*(rowHeight+4),inspector.getWidth()-24,rowHeight};
}
void RackView::timerCallback(){
    auto* host=engine.project();
    if(!host){
        if(!cache.empty()){cache.clear();seen=0xffffffffu;repaint();}
        level.fill(0.f);repaint();return;
    }
    const auto version=host->insertsVersion();
    if(version!=seen){seen=version;cache=host->inserts();}
    const std::array<float,RackController::busTotal> now{host->micPeak.load(),host->beatPeak.load(),host->verbPeak.load(),host->platePeak.load(),host->echoPeak.load(),host->mixPeak.load()};
    for(std::size_t i=0;i<level.size();++i)level[i]=std::max(now[i],level[i]*.86f);
    if(!vocalFader.isMouseButtonDown())vocalFader.setValue(engine.referenceVocalDb.load(),juce::dontSendNotification);
    if(!beatFader.isMouseButtonDown())beatFader.setValue(engine.referenceBeatBalance.load(),juce::dontSendNotification);
    scanButton.setButtonText(controller.catalog.scanning()?u("Dừng quét"):u("Quét plugin"));
    saveButton.setEnabled(!controller.working());
    repaint();
}
int RackView::busAt(juce::Point<int> p) const{
    if(!tracks.contains(p))return -1;
    const int index=(p.y-(tracks.getY()+44))/trackHeight;
    return p.y>=tracks.getY()+44&&index>=0&&index<RackController::busTotal?index:-1;
}
int RackView::stripAt(juce::Point<int> p) const{
    if(!mixer.contains(p))return -1;
    return std::clamp((p.x-mixer.getX())/std::max(1,mixer.getWidth()/RackController::busTotal),0,RackController::busTotal-1);
}
RackView::Target RackView::targetAt(juce::Point<int> p) const{
    const auto list=inBus(selected);
    for(int i=0;i<int(list.size());++i){
        const auto r=rowRect(i);
        if(!r.contains(p))continue;
        Target t;t.id=list[std::size_t(i)].id;t.index=i;t.hit=row;
        const int right=r.getRight();
        if(p.x<r.getX()+36)t.hit=power;
        else if(p.x>=right-34)t.hit=remove;
        else if(p.x>=right-64)t.hit=down;
        else if(p.x>=right-94)t.hit=up;
        else if(p.x>=right-150)t.hit=openIt;
        return t;
    }
    return {};
}
void RackView::mouseDown(const juce::MouseEvent& e){
    pressed=e.getPosition();dragging=false;dragId=-1;
    const int bus=busAt(pressed);
    if(bus>=0){selected=bus;repaint();return;}
    const int strip=stripAt(pressed);
    if(strip>=0){
        const auto cell=mixer.withX(mixer.getX()+strip*(mixer.getWidth()/RackController::busTotal)).withWidth(mixer.getWidth()/RackController::busTotal);
        if(juce::Rectangle<int>(cell.getRight()-48,cell.getY()+34,38,22).contains(pressed)){
            bool anyOn=false;
            for(const auto& r:cache)if(r.bus==strip&&!r.bypass)anyOn=true;
            controller.bypassBus(strip,anyOn);
        }else selected=strip;
        repaint();return;
    }
    if(inspector.contains(pressed)&&juce::Rectangle<int>(inspector.getRight()-56,inspector.getY()+14,40,40).contains(pressed)){
        bool anyOn=false;
        for(const auto& r:cache)if(r.bus==selected&&!r.bypass)anyOn=true;
        controller.bypassBus(selected,anyOn);
        return;
    }
    const auto t=targetAt(pressed);
    if(t.hit==none)return;
    const auto list=inBus(selected);
    const auto& r=list[std::size_t(t.index)];
    switch(t.hit){
        case power:controller.bypass(r.id,!r.bypass);break;
        case remove:controller.remove(r.id);break;
        case openIt:controller.open(r.id);break;
        case up:if(t.index>0)controller.move(r.id,t.index-1);break;
        case down:if(t.index+1<int(list.size()))controller.move(r.id,t.index+1);break;
        case row:dragId=r.id;dragFrom=t.index;dropAt=t.index;break;
        default:break;
    }
}
void RackView::mouseDrag(const juce::MouseEvent& e){
    if(dragId<0)return;
    const auto p=e.getPosition();
    if(!dragging&&std::abs(p.y-pressed.y)<6)return;
    dragging=true;
    const int count=int(inBus(selected).size());
    dropAt=std::clamp((p.y-(inspector.getY()+76))/(rowHeight+4),0,std::max(0,count-1));
    repaint();
}
void RackView::mouseUp(const juce::MouseEvent&){
    if(dragging&&dragId>=0&&dropAt>=0&&dropAt!=dragFrom)controller.move(dragId,dropAt);
    dragging=false;dragId=-1;dropAt=-1;repaint();
}
void RackView::mouseDoubleClick(const juce::MouseEvent& e){
    const auto t=targetAt(e.getPosition());
    if(t.hit==row||t.hit==openIt)controller.open(t.id);
}
void RackView::showAddMenu(){
    if(!engine.project()){controller.say(u("Nạp PJ HÁT LIVE trước khi thêm plugin."));return;}
    menuItems=controller.catalog.effects();
    juce::PopupMenu menu;
    menu.addItem(1,controller.catalog.scanning()?u("Đang quét… (chờ xong để thấy đủ)"):u("Quét lại plugin trong máy"));
    menu.addSeparator();
    if(menuItems.empty())menu.addItem(2,u("Chưa có plugin nào trong danh sách — bấm Quét plugin"),false);
    juce::String maker;
    juce::PopupMenu sub;
    const auto flush=[&]{if(maker.isNotEmpty()&&sub.getNumItems()>0)menu.addSubMenu(maker,sub);sub=juce::PopupMenu();};
    for(std::size_t i=0;i<menuItems.size();++i){
        const auto& d=menuItems[i];
        const auto m=d.manufacturerName.isNotEmpty()?d.manufacturerName:u("Khác");
        if(m!=maker){flush();maker=m;}
        sub.addItem(1000+int(i),d.name);
    }
    flush();
    menu.showMenuAsync(juce::PopupMenu::Options().withTargetComponent(&addButton).withMinimumWidth(240),
        [safe=juce::Component::SafePointer<RackView>(this)](int choice){
            if(!safe||choice<=0)return;
            if(choice==1){safe->controller.catalog.scan();return;}
            const auto index=std::size_t(choice-1000);
            if(choice>=1000&&index<safe->menuItems.size())safe->controller.add(safe->selected,safe->menuItems[index]);
        });
}
void RackView::paint(juce::Graphics& g){
    g.fillAll(backdrop);
    const auto list=inBus(selected);
    // --- header ---
    g.setColour(panel);g.fillRect(header);
    g.setColour(panelEdge);g.drawHorizontalLine(header.getBottom()-1,0.f,float(getWidth()));
    g.setColour(ink);g.setFont(juce::Font(juce::FontOptions(20.f)).boldened());
    g.drawText(u("Bàn làm việc"),16,0,200,header.getHeight(),juce::Justification::centredLeft);
    {
        auto status=header.reduced(12,0);
        status.removeFromLeft(210);status.removeFromRight(110+86+130+24);
        g.setFont(13.f);g.setColour(controller.catalog.scanning()?accent:dim);
        g.drawFittedText(controller.catalog.scanning()||controller.message().isEmpty()?controller.catalog.status():controller.message(),
                         status,juce::Justification::centredLeft,2);
    }
    // --- tracks ---
    g.setColour(dim);g.setFont(juce::Font(juce::FontOptions(12.f)).boldened());
    g.drawText(u("TRACK"),tracks.getX()+16,tracks.getY()+14,120,20,juce::Justification::centredLeft);
    for(int b=0;b<RackController::busTotal;++b){
        const auto r=juce::Rectangle<int>(tracks.getX()+10,tracks.getY()+44+b*trackHeight,tracks.getWidth()-20,trackHeight-6);
        const bool on=b==selected;
        g.setColour(on?juce::Colour(0xff222a3a):panel);g.fillRoundedRectangle(r.toFloat(),6.f);
        if(on){g.setColour(colourOf(b).withAlpha(.6f));g.drawRoundedRectangle(r.toFloat().reduced(.5f),6.f,1.2f);}
        g.setColour(colourOf(b));g.fillRoundedRectangle(r.withWidth(7).toFloat(),3.f);
        int n=0,off=0;
        for(const auto& x:cache)if(x.bus==b){++n;if(x.bypass||x.broken)++off;}
        g.setColour(ink);g.setFont(juce::Font(juce::FontOptions(15.f)).boldened());
        g.drawText(RackController::busName(b),r.getX()+20,r.getY()+6,120,22,juce::Justification::centredLeft);
        g.setColour(dim);g.setFont(12.f);
        g.drawText(juce::String(n)+u(" plugin")+(off>0?u(" · ")+juce::String(off)+u(" tắt"):juce::String()),r.getX()+20,r.getY()+28,150,18,juce::Justification::centredLeft);
        // level
        const auto m=juce::Rectangle<float>(float(r.getRight()-86),float(r.getY()+18),70.f,8.f);
        g.setColour(juce::Colour(0xff0d1117));g.fillRoundedRectangle(m,3.f);
        const float v=std::clamp(level[std::size_t(b)]*1.1f,0.f,1.f);
        g.setColour(v>.9f?juce::Colour(0xffe5697b):colourOf(b));
        if(b!=1)g.fillRoundedRectangle(m.withWidth(m.getWidth()*v),3.f);
    }
    // --- inspector ---
    g.setColour(panelEdge);g.drawVerticalLine(inspector.getX(),float(inspector.getY()),float(inspector.getBottom()));
    g.setColour(colourOf(selected));g.fillRect(inspector.getX()+1,inspector.getY(),inspector.getWidth(),3);
    g.setColour(ink);g.setFont(juce::Font(juce::FontOptions(18.f)).boldened());
    g.drawText(RackController::busName(selected),inspector.getX()+16,inspector.getY()+12,300,26,juce::Justification::centredLeft);
    g.setColour(dim);g.setFont(13.f);
    g.drawText(u("Insert (VST) — ")+juce::String(int(list.size()))+u(" plugin"),inspector.getX()+16,inspector.getY()+40,320,22,juce::Justification::centredLeft);
    {
        bool anyOn=false;
        for(const auto& r:list)if(!r.bypass)anyOn=true;
        drawPower(g,juce::Rectangle<float>(float(inspector.getRight()-50),float(inspector.getY()+22),28.f,28.f),anyOn,colourOf(selected));
    }
    if(!engine.project()){
        g.setColour(dim);g.setFont(15.f);
        g.drawFittedText(u("Chưa có PJ chạy. Nạp HÁT LIVE ở trang chính, rồi mở lại bảng này."),inspector.reduced(40,120),juce::Justification::centred,3);
    }
    for(int i=0;i<int(list.size());++i){
        const auto& x=list[std::size_t(i)];
        const auto r=rowRect(i);
        const bool being=dragging&&x.id==dragId;
        g.setColour(being?juce::Colour(0xff2a3347):panel);g.fillRoundedRectangle(r.toFloat(),6.f);
        g.setColour(panelEdge);g.drawRoundedRectangle(r.toFloat().reduced(.5f),6.f,1.f);
        const bool live=!x.bypass&&!x.broken;
        drawPower(g,juce::Rectangle<float>(float(r.getX()+8),float(r.getY()+9),22.f,22.f),live,x.broken?juce::Colour(0xffe5697b):colourOf(selected));
        g.setColour(live?ink:dim);g.setFont(14.f);
        g.drawText(shown(x)+(x.broken?u("  · đã tắt do lỗi"):juce::String()),r.getX()+42,r.getY(),r.getWidth()-42-160,r.getHeight(),juce::Justification::centredLeft,true);
        const auto right=r.getRight();
        const auto open=juce::Rectangle<int>(right-148,r.getY()+8,50,24);
        g.setColour(x.editable?juce::Colour(0xff2b3a52):juce::Colour(0xff1f2530));g.fillRoundedRectangle(open.toFloat(),4.f);
        g.setColour(x.editable?ink:juce::Colour(0xff4a5365));g.setFont(12.f);g.drawText(u("Mở"),open,juce::Justification::centred);
        drawArrow(g,juce::Rectangle<float>(float(right-92),float(r.getY()),28.f,float(r.getHeight())),true,i>0);
        drawArrow(g,juce::Rectangle<float>(float(right-62),float(r.getY()),28.f,float(r.getHeight())),false,i+1<int(list.size()));
        drawCross(g,juce::Rectangle<float>(float(right-32),float(r.getY()),28.f,float(r.getHeight())));
    }
    if(dragging&&dropAt>=0){
        const auto r=rowRect(dropAt);
        g.setColour(accent);g.fillRect(r.getX(),dropAt>dragFrom?r.getBottom()+1:r.getY()-3,r.getWidth(),3);
    }
    // --- mixer ---
    g.setColour(panel);g.fillRect(mixer);
    g.setColour(panelEdge);g.drawHorizontalLine(mixer.getY(),0.f,float(getWidth()));
    const int strip=mixer.getWidth()/RackController::busTotal;
    for(int b=0;b<RackController::busTotal;++b){
        const auto cell=juce::Rectangle<int>(mixer.getX()+b*strip,mixer.getY(),strip,mixer.getHeight()).reduced(6,8);
        g.setColour(b==selected?juce::Colour(0xff1d2431):juce::Colour(0xff141923));g.fillRoundedRectangle(cell.toFloat(),6.f);
        g.setColour(colourOf(b));g.fillRoundedRectangle(cell.withHeight(24).toFloat(),5.f);
        g.setColour(juce::Colour(0xff0d1117));g.setFont(juce::Font(juce::FontOptions(13.f)).boldened());
        g.drawText(RackController::busName(b),cell.withHeight(24),juce::Justification::centred);
        int n=0;bool anyOn=false;
        for(const auto& x:cache)if(x.bus==b){++n;if(!x.bypass&&!x.broken)anyOn=true;}
        g.setColour(dim);g.setFont(12.f);
        g.drawText(juce::String(n)+u(" insert"),cell.getX()+8,cell.getY()+32,80,18,juce::Justification::centredLeft);
        const auto power=juce::Rectangle<float>(float(cell.getRight()-38),float(cell.getY()+31),22.f,22.f);
        drawPower(g,power,anyOn,colourOf(b));
        // meter + readout
        const float v=std::clamp(level[std::size_t(b)],0.f,1.f);
        const auto meter=juce::Rectangle<float>(float(cell.getRight()-34),float(cell.getY()+64),12.f,148.f);
        g.setColour(juce::Colour(0xff0a0d12));g.fillRoundedRectangle(meter,3.f);
        if(b!=1){
            const float h=meter.getHeight()*v;
            g.setColour(v>.9f?juce::Colour(0xffe5697b):v>.6f?juce::Colour(0xfff1b44c):accent);
            g.fillRoundedRectangle(meter.withTop(meter.getBottom()-h),3.f);
        }
        g.setColour(dim);g.setFont(12.f);
        const juce::String readout=b==1?juce::String(u("nhạc")):v<.0005f?juce::String("-inf"):juce::String(20.f*std::log10(v),1)+" dB";
        g.drawText(readout,cell.getX(),cell.getBottom()-24,cell.getWidth(),18,juce::Justification::centred);
        if(b==0||b==1){
            g.setColour(colourOf(b).withAlpha(.9f));
            const double value=b==0?vocalFader.getValue():beatFader.getValue();
            g.drawText(b==0?juce::String(value,1)+" dB":juce::String(int(std::lround(value*100)))+" %",
                       cell.getX()+8,cell.getY()+58,64,16,juce::Justification::centredLeft);
        }else if(b>=2&&b<=4){
            g.drawText(u("mức FX chung"),cell.getX(),cell.getY()+58,cell.getWidth()-40,16,juce::Justification::centredLeft);
        }
    }
    // --- hint bar ---
    g.setColour(juce::Colour(0xff0d1117));g.fillRect(hint);
    g.setColour(dim);g.setFont(12.f);
    g.drawText(u("Nhấp đúp: mở plugin  ·  Kéo dòng: đổi thứ tự  ·  Nút tròn: bật/tắt  ·  ✕: xóa  ·  Rack tự lưu và áp lại khi nạp PJ"),
               hint.reduced(14,0),juce::Justification::centredLeft);
}
RackWindow::RackWindow(RackController& c,StudioEngine& e,std::function<void(RackView&)> wire)
    :DocumentWindow(u("Bàn làm việc · Vocal Studio"),juce::Colour(0xff11151c),DocumentWindow::allButtons){
    setUsingNativeTitleBar(true);
    auto view=std::make_unique<RackView>(c,e);
    content=view.get();
    if(wire)wire(*content);
    view->setSize(1120,720);
    setContentOwned(view.release(),true);
    setResizable(true,true);
    setResizeLimits(900,600,2400,1600);
    centreWithSize(1120,720);
    setVisible(true);
}
