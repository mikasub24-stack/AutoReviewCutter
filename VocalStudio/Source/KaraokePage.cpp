#include "KaraokePage.h"
namespace {juce::String u(const char* s){return juce::String::fromUTF8(s);}}
KaraokePage::KaraokePage(StudioMain& main):owner(main),browser(main.engine.liveMusic){
    auto& e=owner.engine;auto* settings=owner.settings();e.liveMusic->setSemitones(settings->getIntValue("liveTranspose",0));e.liveMusic->gain=static_cast<float>(settings->getDoubleValue("liveMusicGain",.7));e.monitor=settings->getBoolValue("liveMonitor",false);e.inputChannel=juce::jmax(0,settings->getIntValue("liveInputChannel",0));
    for(auto* c:std::initializer_list<juce::Component*>{&browser,&search,&open,&back,&home,&advanced,&title,&sidebar})addAndMakeVisible(c);
    sidebar.setViewedComponent(&controls,false);sidebar.setScrollBarsShown(true,false);
    for(auto* c:std::initializer_list<juce::Component*>{
        &down,&up,&reset,&devices,&antares,&loadPlugin,&mic,&record,&fixTune,&redetectTone,
        &refreshLatency,&loadRack,&offset,&key,&status,&musicLabel,&micLabel,&noiseLabel,&antaresState,
        &monitorLabel,&music,&micGain,&noise,&monitorVocal,&keySelect,&scaleSelect,&autoKey,&input,
        &fastMonitor,&roomToggle,&resetRoom,&showDetails,&liveSignal,&rackResult,&v3Label,&followSections})
        controls.addAndMakeVisible(c);
    input.setTextWhenNothingSelected(u("Ngõ micro"));input.onChange=[this]{owner.engine.inputChannel=input.getSelectedItemIndex();};
    title.setText(u("VOCAL STUDIO  /  HÁT VỚI YOUTUBE"),juce::dontSendNotification);title.setFont(juce::Font(22,juce::Font::bold));title.setColour(juce::Label::textColourId,juce::Colour(0xff6fe1c7));
    auto button=[](juce::TextButton& b,const char* text,std::function<void()> action){b.setButtonText(u(text));b.onClick=std::move(action);};
    button(open,"Mở / Tìm",[this]{browser.navigate(search.getText());});button(back,"←",[this]{browser.back();});button(home,"YouTube",[this]{browser.home();});search.setTextToShowWhenEmpty(u("Dán link YouTube hoặc nhập tên bài karaoke…"),juce::Colour(0xff8290a3));search.onReturnKey=[this]{browser.navigate(search.getText());};
    button(down,"−½ cung",[this]{change(-1);});button(up,"+½ cung",[this]{change(1);});button(reset,"Về tone gốc",[this]{owner.engine.liveMusic->setSemitones(0);sendKey();});down.setColour(juce::TextButton::buttonColourId,juce::Colour(0xff19564e));up.setColour(juce::TextButton::buttonColourId,juce::Colour(0xff19564e));
    button(advanced,"Studio nâng cao",[this]{leave();});button(devices,"Sound card",[this]{owner.openSoundCard();});button(antares,"Mở Antares",[this]{owner.openAntaresEditor();});button(loadPlugin,"Chọn Antares VST3",[this]{owner.chooseAntaresPlugin();});button(mic,"Bật micro",[this]{auto& e=owner.engine;e.monitor=!e.monitor.load();});button(record,"Thu giọng",[this]{owner.record();});
    v3Label.setText(u("V3 LIVE   ·   KIỂM ÂM"),juce::dontSendNotification);
    v3Label.setFont(juce::Font(juce::FontOptions(17.0f,juce::Font::bold)));
    v3Label.setColour(juce::Label::textColourId,juce::Colour(0xff6fe1c7));
    button(roomToggle,"Vang V3  ·  Chỉnh thêm",[this]{
        roomVisible=!roomVisible;
        roomToggle.setButtonText(u(roomVisible?"Vang V3  ·  Thu gọn":"Vang V3  ·  Chỉnh thêm"));
        resized();
    });
    roomToggle.setColour(juce::TextButton::buttonColourId,juce::Colour(0xff176156));
    button(showDetails,"Micro, tông và Auto-Tune",[this]{
        detailsVisible=!detailsVisible;
        showDetails.setButtonText(u(detailsVisible?"Thu gọn cài đặt":"Micro, tông và Auto-Tune"));
        resized();
    });
    button(resetRoom,"Đặt lại vang V3",[this]{
        for(auto& row:room)row.slider.setValue(row.initial,juce::sendNotificationSync);
        owner.settings()->saveIfNeeded();
    });
    fastMonitor.setButtonText(u("Kiểm âm ít trễ (không nghe Auto-Tune)"));
    fastMonitor.onClick=[this]{
        auto& engine=owner.engine;
        if(owner.isBusy()||engine.monitor.load()||engine.isRecording()||engine.isEqListening()){
            fastMonitor.setToggleState(engine.fastKaraokeMonitor.load(),juce::dontSendNotification);
            owner.status(u("Tắt kiểm âm và dừng thu/nghe bản thu trước khi đổi chế độ."));
            return;
        }
        browser.pause();
        engine.fastKaraokeMonitor.store(fastMonitor.getToggleState());
        owner.status(engine.fastKaraokeMonitor.load()?u("Kiểm âm ít trễ: vẫn có EQ/vang/echo, không nghe Antares. Bật micro rồi phát lại nhạc."):u("Đã về kiểm âm bình thường. Bật micro rồi phát lại nhạc."));
        timerCallback();
    };
    button(refreshLatency,"Cập nhật trễ Antares",[this]{
        if(owner.isBusy())return;
        auto& engine=owner.engine;
        if(engine.monitor.load()||engine.isRecording()||engine.isPlaying()||engine.isEqListening()){
            owner.status(u("Tắt kiểm âm và dừng thu/phát trước khi cập nhật độ trễ."));return;
        }
        browser.pause();
        const auto result=engine.refreshAntaresLatency();
        owner.status(result.wasOk()?engine.karaokeLatencySummary():result.getErrorMessage());
        timerCallback();
    });
    button(fixTune,"Fix méo · Gửi tone",[this]{
        if(owner.isBusy())return;
        forceToneSend=true;sendKey();
        if(!owner.engine.isRecording()&&lastKey>=0)owner.save();
        owner.status(lastKey<0?u("Đang dò tone từ nhạc, chưa gửi Key/Scale."):owner.engine.toneLinkStatus);
    });fixTune.setColour(juce::TextButton::buttonColourId,juce::Colour(0xff19564e));
    button(redetectTone,"Dò lại",[this]{
        if(owner.isBusy())return;
        autoKey.setToggleState(true,juce::dontSendNotification);
        auto& m=*owner.engine.liveMusic;m.beginSong();toneLock.clear(m.key().generation);forceToneSend=true;sendKey();
    });
    for(auto* label:{&liveSignal,&rackResult}){
        label->setFont(juce::Font(juce::FontOptions(12.0f)));
        label->setJustificationType(juce::Justification::centredLeft);
        label->setColour(juce::Label::textColourId,juce::Colour(0xffb2c4d6));
    }
    button(loadRack,"Tự nạp FX đã cài",[this]{
        if(owner.isBusy())return;
        lastRackResult=owner.engine.loadVocalRack();
        owner.status(lastRackResult);
        timerCallback();
    });
    auto slider=[](juce::Slider& s,double lo,double hi,double step){s.setRange(lo,hi,step);s.setSliderStyle(juce::Slider::LinearHorizontal);s.setTextBoxStyle(juce::Slider::TextBoxRight,false,65,22);};slider(music,0,1.5,.01);music.setValue(e.liveMusic->gain.load(),juce::dontSendNotification);music.onValueChange=[this]{owner.engine.liveMusic->gain=static_cast<float>(music.getValue());};slider(micGain,-24,12,.1);micGain.setTextValueSuffix(" dB");micGain.setValue(e.inputDb.load(),juce::dontSendNotification);micGain.onValueChange=[this]{owner.engine.inputDb=static_cast<float>(micGain.getValue());};
    const auto defaults=vocal::preset(5);
    auto& wet=e.v3Room;
    auto addRoom=[&](int i,const char* name,const char* property,std::atomic<float>& value,
                     float initial,double maximum,double step=.5,double scale=100.,double minimum=0.,const char* suffix=" %"){
        auto& row=room[static_cast<size_t>(i)];
        controls.addAndMakeVisible(row.label);controls.addAndMakeVisible(row.slider);
        row.label.setText(u(name),juce::dontSendNotification);
        slider(row.slider,minimum,maximum,step);row.slider.setTextValueSuffix(suffix);
        row.initial=initial*scale;
        row.slider.setDoubleClickReturnValue(true,row.initial);
        const juce::String keyName=juce::String("v3LiveRoom.")+property;
        const auto saved=settings->getDoubleValue(keyName,row.initial);
        row.slider.setValue(std::isfinite(saved)?juce::jlimit(minimum,maximum,saved):row.initial,juce::dontSendNotification);
        value.store(static_cast<float>(row.slider.getValue()/scale));
        row.slider.onValueChange=[this,control=&row.slider,target=&value,keyName,scale]{
            const double v=control->getValue();
            target->store(static_cast<float>(v/scale));
            owner.settings()->setValue(keyName,v);
        };
    };
    addRoom(0,"Vang dài","long",wet.reverb,defaults.reverb,40);
    addRoom(1,"Đuôi vang","tail",wet.decaySeconds,defaults.decaySeconds,4,.05,1,.3," s");
    addRoom(2,"Echo","echo",wet.delay,defaults.delay,30);
    addRoom(3,"Vang ngắn","short",wet.shortReverb,defaults.shortReverb,30);
    addRoom(4,"Vang quyện","glue",wet.glue,defaults.glue,100,1);
    addRoom(5,"Rộng phòng","width",wet.spread,defaults.spread,100,1);
    addRoom(6,"Độ xa","distance",wet.distance,defaults.distance,100,1);
    addRoom(7,"Vang né giọng","duck",wet.reverbDuck,defaults.reverbDuck,100,1);
    addRoom(8,"Trễ đầu vang","predelay",wet.preDelayMs,defaults.preDelayMs,100,1,1,0," ms");
    addRoom(9,"Trễ echo","echoTime",wet.delayMs,defaults.delayMs,800,1,1,40," ms");
    addRoom(10,"Lặp echo","echoRepeat",wet.delayFeedback,defaults.delayFeedback,65,1);
    const double savedMonitor=settings->getDoubleValue("karaokeMonitorVocalDb",0.0);
    e.monitorVocalDb.store(std::isfinite(savedMonitor)?static_cast<float>(juce::jlimit(-18.0,18.0,savedMonitor)):0.0f);
    monitorLabel.setText(u("Giọng tai nghe"),juce::dontSendNotification);
    slider(monitorVocal,-18,18,.5);monitorVocal.setTextValueSuffix(" dB");
    monitorVocal.setValue(e.monitorVocalDb.load(),juce::dontSendNotification);
    monitorVocal.onValueChange=[this]{
        owner.engine.monitorVocalDb.store(static_cast<float>(monitorVocal.getValue()));
        owner.settings()->setValue("karaokeMonitorVocalDb",monitorVocal.getValue());
    };
    noiseLabel.setText(u("Lọc ồn nhẹ"),juce::dontSendNotification);
    slider(noise,0,100,1);noise.setTextValueSuffix(" %");
    noise.onValueChange=[this]{if(!owner.isBusy())owner.engine.noiseReduction=static_cast<float>(noise.getValue()*.01);};
    musicLabel.setText(u("Âm lượng nhạc"),juce::dontSendNotification);micLabel.setText(u("Gain micro"),juce::dontSendNotification);offset.setFont(juce::Font(36,juce::Font::bold));offset.setJustificationType(juce::Justification::centred);key.setJustificationType(juce::Justification::centred);status.setMultiLine(true);status.setReadOnly(true);status.setScrollbarsShown(true);
    followSections.setButtonText(u("Tự theo chuyển tông trong bài"));
    followSections.setToggleState(settings->getBoolValue("liveFollowSections",true),juce::dontSendNotification);
    followSections.onClick=[this]{sendKey();};
    autoKey.setButtonText(u("Tự dò tone → Antares"));autoKey.setToggleState(settings->getBoolValue("liveAutoKey",true),juce::dontSendNotification);autoKey.onClick=[this]{forceToneSend=true;sendKey();};
    keySelect.addItemList({"C","C# / Db","D","D# / Eb","E","F","F# / Gb","G","G# / Ab","A","A# / Bb","B"},1);keySelect.setSelectedId(settings->getIntValue("liveManualKey",1),juce::dontSendNotification);scaleSelect.addItem("Major",1);scaleSelect.addItem("Minor",2);scaleSelect.setSelectedId(settings->getIntValue("liveManualScale",1),juce::dontSendNotification);keySelect.onChange=[this]{sendKey();};scaleSelect.onChange=[this]{sendKey();};
    browser.navigate(settings->getValue("liveURL","https://www.youtube.com/"));timerCallback();startTimerHz(10);
}
KaraokePage::~KaraokePage(){stopTimer();auto* p=owner.settings();p->setValue("liveTranspose",owner.engine.liveMusic->semitones());p->setValue("liveMusicGain",owner.engine.liveMusic->gain.load());p->setValue("liveMonitor",owner.engine.monitor.load());p->setValue("liveInputChannel",owner.engine.inputChannel.load());p->setValue("liveFollowSections",followSections.getToggleState());p->setValue("liveAutoKey",autoKey.getToggleState());p->setValue("liveManualKey",keySelect.getSelectedId());p->setValue("liveManualScale",scaleSelect.getSelectedId());if(browser.address().startsWith("https://"))p->setValue("liveURL",browser.address());}
void KaraokePage::leave(){if(owner.engine.isRecording()){owner.status(u("Dừng thu giọng trước khi chuyển Studio."));return;}browser.pause();setVisible(false);owner.showQuickMode(false);}
void KaraokePage::change(int step){auto& m=*owner.engine.liveMusic;m.setSemitones(m.semitones()+step);sendKey();timerCallback();}
void KaraokePage::sendKey(){
    auto& e=owner.engine;auto& music=*e.liveMusic;auto source=music.key();
    const bool ad=browser.advertisement();
    const juce::URL address(browser.address());
    juce::String video;
    const auto names=address.getParameterNames(),values=address.getParameterValues();
    const int watch=names.indexOf("v");
    if(watch>=0)video=values[watch];
    else{
        const auto path=address.getSubPath().trimCharactersAtStart("/");
        if(path.startsWith("shorts/")||path.startsWith("live/"))video=path.fromFirstOccurrenceOf("/",false,false).upToFirstOccurrenceOf("/",false,false);
        else if(address.getDomain()=="youtu.be")video=path.upToFirstOccurrenceOf("/",false,false);
    }
    if(video.length()!=11||!video.containsOnly("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"))video={};
    const auto identity=video.isNotEmpty()?("video:"+video).toStdString():("stream:"+juce::String(source.generation)).toStdString();
    // Address change starts a fresh analysis epoch. Seek and ads may reset analysis,
    // but cannot unlock a confirmed key for a named YouTube video.
    if(toneLock.select(identity,source.generation)&&video.isNotEmpty()){
        music.beginSong();source=music.key();toneLock.clear(source.generation);forceToneSend=true;
    }
    if(wasAd&&!ad){
        music.beginSong();source=music.key();
    }
    wasAd=ad;
    const bool automatic=autoKey.getToggleState();
    const bool follow=automatic&&followSections.getToggleState();
    toneLock.observe(source,ad,follow);
    const auto locked=toneLock.get();
    const bool changing=follow&&toneLock.waiting();
    const int base=automatic?locked.tonic:keySelect.getSelectedId()-1;
    const bool minor=automatic?locked.minor:scaleSelect.getSelectedId()==2;
    const int note=changing||base<0?-1:(base+music.semitones()+24)%12;
    if(!ad&& (note!=lastKey||minor!=lastMinor||lastPlugin!=e.pluginInstance()||forceToneSend)){
        const auto sent=e.setLiveSongKey(note,minor);
        lastPlugin=e.pluginInstance();lastKey=note;lastMinor=minor;forceToneSend=false;
        if(sent.failed())owner.status(sent.getErrorMessage());
    }
    const auto text=changing?u("Chuyển tông · chờ xác nhận…"):note<0?u("Đang nghe nhạc để dò tone…"):
        (follow?u("Đang theo tông "):automatic?u("Giữ tông "):u("Chọn tay "))+juce::String(vocal::noteName(60+note))+(minor?" minor":" major");
    key.setText(ad?u("Quảng cáo · không gửi tone mới"):text,juce::dontSendNotification);
}
void KaraokePage::timerCallback(){if(!isVisible())return;auto& e=owner.engine;const auto names=e.inputNames();if(input.getNumItems()!=names.size()||(names.size()>0&&input.getItemText(0)!=names[0])){input.clear(juce::dontSendNotification);input.addItemList(names,1);}input.setSelectedItemIndex(e.inputChannel.load(),juce::dontSendNotification);sendKey();const int n=e.liveMusic->semitones();offset.setText((n>0?"+":"")+juce::String(n)+u(" bán âm"),juce::dontSendNotification);down.setEnabled(n>-12);up.setEnabled(n<12);keySelect.setEnabled(!autoKey.getToggleState());scaleSelect.setEnabled(!autoKey.getToggleState());record.setButtonText(e.isRecording()?u("Dừng thu giọng"):u("Thu giọng"));
    if(!micGain.isMouseButtonDown())micGain.setValue(e.inputDb.load(),juce::dontSendNotification);
    if(!noise.isMouseButtonDown())noise.setValue(e.noiseReduction.load()*100,juce::dontSendNotification);
    const bool micOn=e.monitor.load(),quick=e.fastKaraokeMonitor.load();
    const auto onColour=juce::Colour(0xff69ddc3),offColour=juce::Colour(0xffadb9ca);
    const auto processed=e.monitorVocalPeak.load(),wet=e.monitorEffectsPeak.load();
    const auto micText=!e.monitor.load()?u("Mic trong app: Tắt"):
        (processed>.001f?u("Mic qua app: Có tiếng"):u("Mic qua app: Chờ tiếng"));
    const auto wetText=wet>.001f?u("Vang có tín hiệu"):u("Vang chờ tiếng");
    liveSignal.setText(micOn?micText+"  |  "+wetText:u("Bật mic để nghe V3 qua tai nghe"),juce::dontSendNotification);
    const bool compLoaded=e.vendorCompressorActive(),essLoaded=e.vendorDeEsserActive();
    const bool eqLoaded=e.vendorColorEqActive();
    juce::String rack=u("FX: ");
    if(!compLoaded&&!essLoaded&&!eqLoaded)rack+=u("Bộ có sẵn trong app");
    else{
        juce::StringArray plugins;
        if(eqLoaded)plugins.add("Pro-Q 3");
        if(compLoaded)plugins.add("Pro-C 2");
        if(essLoaded)plugins.add("Pro-DS");
        rack+=plugins.joinIntoString(" + ");
    }
    if(lastRackResult.isNotEmpty()){
        rack+="\n"+lastRackResult;
        rackResult.setTooltip(lastRackResult);
    }
    rackResult.setText(rack,juce::dontSendNotification);
    followSections.setEnabled(autoKey.getToggleState()&&!owner.isBusy());
    mic.setButtonText(micOn?u("Mic: BẬT · Tắt"):u("Mic: TẮT · Bật"));
    mic.setColour(juce::TextButton::buttonColourId,micOn?juce::Colour(0xff19564e):juce::Colour(0xff2a3544));
    autoKey.setButtonText(autoKey.getToggleState()?u("Tự dò tone: ĐANG BẬT"):u("Tự dò tone: ĐANG TẮT"));
    fastMonitor.setToggleState(quick,juce::dontSendNotification);
    fastMonitor.setButtonText(quick?u("Ít trễ: BẬT (không nghe Antares)"):u("Ít trễ: TẮT (nghe Antares nếu bật)"));
    auto tuneText=!e.pluginInstance()?u("Auto-Tune: CHƯA NẠP"):
        quick?u("Auto-Tune: KHÔNG NGHE (ít trễ)"):
        e.isPluginBypassed()?(e.isWaitingForAntaresKey()?u("Auto-Tune: TẠM NGẮT · chờ tone"):u("Auto-Tune: TẮT (bypass)")):
        micOn?u("Auto-Tune: ĐANG BẬT"):u("Auto-Tune: BẬT · mic đang tắt");
    antaresState.setText(tuneText,juce::dontSendNotification);
    antaresState.setColour(juce::Label::textColourId,e.pluginInstance()&&!quick&&!e.isPluginBypassed()?onColour:offColour);
    refreshLatency.setEnabled(!owner.isBusy()&&!e.monitor.load()&&!e.isRecording()&&!e.isPlaying()&&!e.isEqListening()&&e.pluginInstance());
    auto info=e.karaokeLatencySummary();
    if(detailsVisible)info+="\n"+e.deviceSummary(false)+"\n"+e.pluginName()+"\n"+e.toneLinkStatus;
    if(quick)info+=u("\nChế độ ít trễ bỏ qua Auto-Tune. V3 vẫn hoạt động.");
    micLabel.setFont(12);micLabel.setText("Mic "+juce::String(vocal::gainToDb(e.inputPeak.load()),0)+" dBFS",juce::dontSendNotification);
    if(e.inputClipped.load())info+=u("\n\nMIC CLIP: giảm núm gain trên UPod Pro. Méo do quá tải đầu vào không thể sửa hoàn toàn bằng phần mềm.");
    if(browser.error().isNotEmpty())info+="\nYouTube: "+browser.error();if(browser.advertisement())info+=u("\nĐang phát quảng cáo · tạm chờ dò tone bài.");
    if(detailsVisible)info+=u("\n\nTắt Direct Out trên UPod khi dùng tai nghe qua app. File WAV lưu giọng gốc.\n\n")+owner.userStatus();
    if(status.getText()!=info)status.setText(info,false);
    repaint();
}
void KaraokePage::resized(){const int w=getWidth(),h=getHeight(),x=w-310;title.setBounds(20,12,w-330,40);advanced.setBounds(w-190,18,170,30);back.setBounds(20,66,40,32);home.setBounds(68,66,90,32);search.setBounds(168,66,x-282,32);open.setBounds(x-104,66,94,32);browser.setBounds(20,110,x-30,h-130);sidebar.setBounds(x,64,300,h-80);
    const int sx=0;int y=0;
    v3Label.setBounds(sx,y,290,28);y+=32;
    devices.setBounds(sx,y,140,32);mic.setBounds(sx+146,y,144,32);y+=36;
    liveSignal.setBounds(sx,y,290,24);y+=31;
    monitorLabel.setBounds(sx,y,108,29);monitorVocal.setBounds(sx+108,y,182,29);y+=34;
    musicLabel.setBounds(sx,y,112,26);music.setBounds(sx+112,y,178,26);y+=36;
    for(size_t i=0;i<room.size();++i){
        auto& row=room[i];
        if(i==3){roomToggle.setBounds(sx,y,290,30);y+=36;}
        const bool visible=i<3||roomVisible;
        row.label.setVisible(visible);row.slider.setVisible(visible);
        if(visible){row.label.setBounds(sx,y,108,28);row.slider.setBounds(sx+108,y,182,28);y+=31;}
    }
    resetRoom.setVisible(roomVisible);
    if(roomVisible){resetRoom.setBounds(sx,y,290,30);y+=38;}
    record.setBounds(sx,y,290,31);y+=36;
    key.setBounds(sx,y,290,26);y+=28;antaresState.setBounds(sx,y,290,26);y+=32;
    showDetails.setBounds(sx,y,290,30);y+=36;
    for(auto* c:std::initializer_list<juce::Component*>{
        &down,&up,&reset,&antares,&loadPlugin,&fixTune,&redetectTone,&refreshLatency,&loadRack,
        &offset,&micLabel,&noiseLabel,&micGain,&noise,&keySelect,&scaleSelect,&autoKey,&input,
        &fastMonitor,&rackResult,&followSections})c->setVisible(detailsVisible);
    if(!detailsVisible){
        status.setBounds(sx,y,290,100);controls.setSize(290,y+108);return;
    }
    loadRack.setBounds(sx,y,290,30);y+=32;
    rackResult.setBounds(sx,y,290,62);y+=66;
    noiseLabel.setBounds(sx,y,108,28);noise.setBounds(sx+108,y,182,28);y+=34;
    input.setBounds(sx,y,290,28);y+=34;fastMonitor.setBounds(sx,y,290,29);y+=34;refreshLatency.setBounds(sx,y,290,30);y+=36;offset.setBounds(sx,y,290,48);y+=58;down.setBounds(sx,y,140,52);up.setBounds(sx+150,y,140,52);y+=62;reset.setBounds(sx+50,y,190,30);y+=40;autoKey.setBounds(sx,y,290,26);y+=29;followSections.setBounds(sx,y,290,26);y+=31;keySelect.setBounds(sx,y,140,28);scaleSelect.setBounds(sx+150,y,140,28);y+=37;
    micLabel.setBounds(sx,y,105,27);micGain.setBounds(sx+105,y,185,27);y+=32;
    fixTune.setBounds(sx,y,190,36);redetectTone.setBounds(sx+198,y,92,36);y+=44;loadPlugin.setBounds(sx,y,165,30);antares.setBounds(sx+173,y,117,30);y+=39;status.setBounds(sx,y,290,340);controls.setSize(290,y+346);}
void KaraokePage::paint(juce::Graphics& g){g.fillAll(juce::Colour(0xff10151e));g.setColour(juce::Colour(0xff222c3a));g.drawVerticalLine(getWidth()-322,64,static_cast<float>(getHeight()-20));}
