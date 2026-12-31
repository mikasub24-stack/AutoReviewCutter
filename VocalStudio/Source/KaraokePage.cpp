#include "KaraokePage.h"
namespace {juce::String u(const char* s){return juce::String::fromUTF8(s);}}
KaraokePage::KaraokePage(StudioMain& main):owner(main),browser(main.engine.liveMusic){
    auto& e=owner.engine;auto* settings=owner.settings();e.liveMusic->setSemitones(settings->getIntValue("liveTranspose",0));e.liveMusic->gain=static_cast<float>(settings->getDoubleValue("v3OnlyBackingGain",.7));const bool restoreMic=settings->getBoolValue("liveMonitor",false);e.inputChannel=juce::jmax(0,settings->getIntValue("liveInputChannel",0));
    for(auto* c:std::initializer_list<juce::Component*>{&browser,&search,&open,&back,&home,&takes,&title,&sidebar})addAndMakeVisible(c);
    sidebar.setViewedComponent(&controls,false);sidebar.setScrollBarsShown(true,false);
    for(auto* c:std::initializer_list<juce::Component*>{
        &down,&up,&reset,&devices,&antares,&loadPlugin,&mic,&record,&fixTune,&redetectTone,
        &refreshLatency,&offset,&key,&status,&musicLabel,&micLabel,&antaresState,
        &monitorLabel,&music,&micGain,&monitorVocal,&keySelect,&scaleSelect,&autoKey,&input,
        &roomToggle,&resetRoom,&showDetails,&liveSignal,&levelLabel,&selectV3,&selectV4,&followSections})
        controls.addAndMakeVisible(c);
    input.setTextWhenNothingSelected(u("Ngõ micro"));input.onChange=[this]{owner.engine.inputChannel=input.getSelectedItemIndex();};
    title.setText(u("VOCAL STUDIO  /  HÁT VỚI YOUTUBE"),juce::dontSendNotification);title.setFont(juce::Font(22,juce::Font::bold));title.setColour(juce::Label::textColourId,juce::Colour(0xff6fe1c7));
    auto button=[](juce::TextButton& b,const char* text,std::function<void()> action){b.setButtonText(u(text));b.onClick=std::move(action);};
    button(open,"Mở / Tìm",[this]{browser.navigate(search.getText());});button(back,"←",[this]{browser.back();});button(home,"YouTube",[this]{browser.home();});search.setTextToShowWhenEmpty(u("Dán link YouTube hoặc nhập tên bài karaoke…"),juce::Colour(0xff8290a3));search.onReturnKey=[this]{browser.navigate(search.getText());};
    button(down,"−½ cung",[this]{change(-1);});button(up,"+½ cung",[this]{change(1);});button(reset,"Về tone gốc",[this]{owner.engine.liveMusic->setSemitones(0);sendKey();});down.setColour(juce::TextButton::buttonColourId,juce::Colour(0xff19564e));up.setColour(juce::TextButton::buttonColourId,juce::Colour(0xff19564e));
    button(takes,"Thư mục thu",[this]{owner.engine.session().getChildFile("Audio").revealToUser();});button(devices,"Sound card",[this]{owner.openSoundCard();});button(antares,"Mở Antares",[this]{owner.openAntaresEditor();});button(loadPlugin,"Chọn Antares VST3",[this]{owner.chooseAntaresPlugin();});button(mic,"Bật micro",[this]{auto& e=owner.engine;e.monitor=!e.monitor.load();});button(record,"Thu giọng",[this]{owner.record();});
    button(selectV3,"V3 Live",[this]{ chooseVocalStyle(false); });
    button(selectV4,"V4 Live",[this]{ chooseVocalStyle(true); });
    for(auto* choice:{&selectV3,&selectV4,&live2024Button}){
        choice->setColour(juce::TextButton::buttonColourId,juce::Colour(0xff232f40));
        choice->setColour(juce::TextButton::buttonOnColourId,juce::Colour(0xff72e2c7));
        choice->setColour(juce::TextButton::textColourOnId,juce::Colour(0xff0a2924));
        choice->setColour(juce::TextButton::textColourOffId,juce::Colour(0xffe3eaf4));
    }
    button(roomToggle,"Chỉnh thêm",[this]{
        roomVisible=!roomVisible;
        updateRoomTitle();
        resized();
    });
    roomToggle.setColour(juce::TextButton::buttonColourId,juce::Colour(0xff176156));
    button(showDetails,"Micro, tông và Auto-Tune",[this]{
        detailsVisible=!detailsVisible;
        showDetails.setButtonText(u(detailsVisible?"Thu gọn cài đặt":"Micro, tông và Auto-Tune"));
        resized();
    });
    button(resetRoom,"Đặt lại vang V3",[this]{
        for(auto& row:room)row.slider.setValue(row.defaults[useV4],juce::sendNotificationSync);
        owner.settings()->saveIfNeeded();
    });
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
    for(auto* label:{&liveSignal,&levelLabel}){
        label->setFont(juce::Font(juce::FontOptions(12.0f)));
        label->setJustificationType(juce::Justification::centredLeft);
        label->setColour(juce::Label::textColourId,juce::Colour(0xffb2c4d6));
    }
    auto slider=[](juce::Slider& s,double lo,double hi,double step){s.setRange(lo,hi,step);s.setSliderStyle(juce::Slider::LinearHorizontal);s.setTextBoxStyle(juce::Slider::TextBoxRight,false,65,22);};slider(music,0,1.5,.01);music.setValue(e.liveMusic->gain.load(),juce::dontSendNotification);music.onValueChange=[this]{auto& eng=owner.engine;const auto g=static_cast<float>(music.getValue());if(eng.live2024Active()){eng.referenceBeatBalance=g;owner.settings()->setValue("live2024BeatBalance",g);}else eng.liveMusic->gain=g;};slider(micGain,-24,12,.1);micGain.setTextValueSuffix(" dB");micGain.setValue(e.inputDb.load(),juce::dontSendNotification);micGain.onValueChange=[this]{owner.engine.inputDb=static_cast<float>(micGain.getValue());};
    const auto three=vocal::livePreset(false),four=vocal::livePreset(true);
    auto addRoom=[&](int i,const char* name,const char* property,auto field,auto param,
                     double maximum,double step=.5,double scale=100.,double minimum=0.,const char* suffix=" %"){
        auto& row=room[static_cast<size_t>(i)];
        controls.addAndMakeVisible(row.label);controls.addAndMakeVisible(row.slider);
        row.label.setText(u(name),juce::dontSendNotification);
        slider(row.slider,minimum,maximum,step);row.slider.setTextValueSuffix(suffix);
        row.property=property;row.scale=scale;
        row.defaults={three.*param*scale,four.*param*scale};
        row.targets={&(e.v3Room.*field),&(e.v4Room.*field)};
        for(int k=0;k<2;++k){
            const auto keyName=juce::String(k?"v4LiveRoom.":"v3OnlyRoom.")+property;
            const double saved=settings->getDoubleValue(keyName,row.defaults[k]);
            row.slider.setValue(std::isfinite(saved)?juce::jlimit(minimum,maximum,saved):row.defaults[k],juce::dontSendNotification);
            row.targets[k]->store(static_cast<float>(row.slider.getValue()/scale));
        }
        row.slider.onValueChange=[this,control=&row]{
            const double v=control->slider.getValue();
            control->targets[useV4]->store(static_cast<float>(v/control->scale));
            owner.settings()->setValue(juce::String(useV4?"v4LiveRoom.":"v3OnlyRoom.")+control->property,v);
        };
    };
    using Bank=StudioEngine::V3Room;
    using Params=vocal::VocalParameters;
    addRoom(0,"Vang dài","long",&Bank::reverb,&Params::reverb,40);
    addRoom(1,"Đuôi vang","tail",&Bank::decaySeconds,&Params::decaySeconds,4,.05,1,.3," s");
    addRoom(2,"Echo","echo",&Bank::delay,&Params::delay,30);
    addRoom(3,"Vang ngắn","short",&Bank::shortReverb,&Params::shortReverb,30);
    addRoom(4,"Vang quyện","glue",&Bank::glue,&Params::glue,100,1);
    addRoom(5,"Rộng phòng","width",&Bank::spread,&Params::spread,100,1);
    addRoom(6,"Độ xa","distance",&Bank::distance,&Params::distance,100,1);
    addRoom(7,"Vang né giọng","duck",&Bank::reverbDuck,&Params::reverbDuck,100,1);
    addRoom(8,"Trễ đầu vang","predelay",&Bank::preDelayMs,&Params::preDelayMs,100,1,1,0," ms");
    addRoom(9,"Trễ echo","echoTime",&Bank::delayMs,&Params::delayMs,800,1,1,40," ms");
    addRoom(10,"Lặp echo","echoRepeat",&Bank::delayFeedback,&Params::delayFeedback,65,1);
    auto addTone=[&](int i,const char* name,const char* property,std::atomic<float>& target,
                     double minimum,double maximum,double step,const char* suffix,double scale=1.){
        auto& row=tone[static_cast<size_t>(i)];
        controls.addAndMakeVisible(row.label);controls.addAndMakeVisible(row.slider);
        row.label.setText(u(name),juce::dontSendNotification);
        slider(row.slider,minimum,maximum,step);row.slider.setTextValueSuffix(suffix);
        row.slider.setDoubleClickReturnValue(true,0.);
        row.target=&target;row.property=property;row.scale=scale;
        row.slider.setValue(0.,juce::dontSendNotification);
        target.store(0.f);
        row.slider.onValueChange=[this,control=&row]{
            const double v=control->slider.getValue();
            control->target->store(static_cast<float>(v/control->scale));
            owner.settings()->setValue(juce::String(useV4?"liveTone4.":"liveTone3.")+control->property,v);
        };
    };
    addTone(0,"Trầm","low",e.toneLow,-12,6,.5," dB");
    addTone(1,"Dày / ấm","body",e.toneBody,-9,6,.5," dB");
    addTone(2,"Nổi","front",e.toneFront,-6,12,.5," dB");
    addTone(3,"Trong","clear",e.toneClear,-6,12,.5," dB");
    addTone(4,"Ngọt","sweet",e.toneSweet,0,100,1," %",100.);
    addTone(5,"Mượt","smooth",e.toneSmooth,0,100,1," %",100.);
    addTone(6,"Giọng đôi","double",e.toneDouble,0,100,1," %",100.);
    controls.addAndMakeVisible(toneTitle);controls.addAndMakeVisible(proVoice);controls.addAndMakeVisible(toneReset);controls.addAndMakeVisible(formantSwitch);
    controls.addAndMakeVisible(live2024Button);
    controls.addAndMakeVisible(installLive2024Button);
    controls.addAndMakeVisible(referencePlugins);
    controls.addAndMakeVisible(openAntares);
    controls.addAndMakeVisible(openRack);
    for(auto* c:std::initializer_list<juce::Component*>{&projectState,&projectList,&projectDetails,&cancelProject,&projectProgress})
        controls.addChildComponent(c);
    projectState.setFont(juce::Font(juce::FontOptions(14.f)));
    projectState.setJustificationType(juce::Justification::centredLeft);
    projectProgress.setPercentageDisplay(true);
    projectList.setViewedComponent(&projectCards,false);projectList.setScrollBarsShown(true,false);projectList.setScrollBarThickness(9);
    button(projectDetails,"Xem 20 ô plugin",[this]{
        expandedProject=!expandedProject;
        resized();
    });
    button(cancelProject,"Huỷ nạp",[this]{cancelLoad();});
    {
        auto safe=juce::Component::SafePointer<KaraokePage>(this);
        owner.engine.slotMessage=[safe](const juce::String& text){if(safe)safe->owner.status(text);};
    }
    button(referencePlugins,"Mở plugin HÁT LIVE",[this]{
        const auto slots=owner.engine.referenceSlots();
        if(slots.isEmpty()){owner.status(u("Nạp file HÁT LIVE trước để thấy các ô plugin."));return;}
        juce::PopupMenu menu;
        for(int i=0;i<slots.size();++i)
            menu.addItem(i+1,slots[i],owner.engine.referenceSlotEditable(i));
        auto safe=juce::Component::SafePointer<KaraokePage>(this);
        menu.showMenuAsync(juce::PopupMenu::Options().withTargetComponent(referencePlugins),[safe](int choice){
            if(!safe||choice<=0)return;
            auto& q=*safe;
            if(!q.owner.engine.showProjectSlot(choice-1))
                q.owner.status(u("Không mở được bảng chỉnh plugin."));
        });
    });
    rack=std::make_unique<RackController>(owner.engine);
    button(openRack,"Bàn làm việc: insert và mixer",[this]{showRack();});
    button(openAntares,"Mở Antares",[this]{
        const auto slots=owner.engine.referenceSlots();
        int index=-1;
        for(int i=0;i<slots.size();++i)if(slots[i].containsIgnoreCase("Auto-Tune")){index=i;break;}
        if(index<0){owner.status(u("HÁT LIVE chưa có ô Auto-Tune."));return;}
        if(!owner.engine.referenceSlotEditable(index)){owner.status(u("Bảng Antares không dùng được ở ô này (plugin đã bị tắt sau khi sập). PJ vẫn chạy; tông vẫn được gửi tự động."));return;}
        if(!owner.engine.showProjectSlot(index))owner.status(u("Không mở được bảng Antares."));
    });
    // Store the owner's imported project outside the app folder so install-over preserves it.
    live2024LocalFile=owner.settings()->getFile().getSiblingFile("Presets").getChildFile("HAT-LIVE-2024.cpr");
    live2024Installed=live2024LocalFile.existsAsFile();
    button(live2024Button,"HÁT LIVE",[this]{
        if(!canSwitchLive2024())return;
        if(owner.engine.live2024Active())return;
        if(live2024Installed){
            useInstalledLive2024();
        }else{
            installLive2024();
        }
    });
    button(installLive2024Button,"Nạp project",[this]{
        if(canSwitchLive2024())installLive2024();
    });
    e.liveFormantEnabled.store(settings->getBoolValue("liveFormantStudio",false));
    button(formantSwitch,"Đổi chất giọng: TẮT",[this]{
        auto& engine=owner.engine;
        if(engine.monitor.load()){owner.status(u("Tắt mic trước khi đổi để tránh giật tiếng kiểm âm."));return;}
        const bool enable=!engine.liveFormantEnabled.load();
        engine.liveFormantEnabled.store(enable);
        owner.settings()->setValue("liveFormantStudio",enable);owner.settings()->saveIfNeeded();
    });
    toneTitle.setText(u("MÀU GIỌNG · nghe ngay khi hát"),juce::dontSendNotification);
    toneTitle.setFont(juce::Font(13,juce::Font::bold));
    toneTitle.setColour(juce::Label::textColourId,juce::Colour(0xff6fe1c7));
    button(proVoice,"Giọng thợ · như video mẫu",[this]{applyProVoice();});
    proVoice.setColour(juce::TextButton::buttonColourId,juce::Colour(0xff2f6a9c));
    button(toneReset,"Màu gốc",[this]{
        for(auto& row:tone)row.slider.setValue(0.,juce::sendNotificationSync);
        owner.settings()->saveIfNeeded();
        owner.status(u("Đã trả màu giọng về gốc. Vang giữ nguyên."));
    });
    const bool previousV4=settings->getIntValue("liveVoiceVersion",3)==4;
    if(!settings->getBoolValue("liveToneBanksV1",false)){
        const auto legacy=[&](const juce::String& name){return settings->getDoubleValue(juce::String("liveTone.")+name,0.);};
        const bool oldPro=(legacy("low")<=-5.5&&legacy("front")>=7.&&legacy("clear")>=4.5&&legacy("smooth")>=50.);
        const auto softer=vocal::proVoiceTone();
        const float replaced[]{softer.lowDb,softer.bodyDb,softer.frontDb,softer.clearDb,softer.sweet*100.f,softer.smooth*100.f,softer.doubled*100.f};
        const auto prefix=juce::String(previousV4?"liveTone4.":"liveTone3.");
        for(size_t i=0;i<tone.size();++i){
            const auto saved=legacy(tone[i].property);
            if(std::isfinite(saved))settings->setValue(prefix+tone[i].property,oldPro?static_cast<double>(replaced[i]):saved);
        }
        // Legacy keys remain available to old installers; both known presets start independently now.
        settings->setValue("liveToneBanksV1",true);
        settings->saveIfNeeded();
    }
    selectStyle(false);
    const double savedMonitor=settings->getDoubleValue("v3OnlyMonitorDb",0.0);
    e.monitorVocalDb.store(std::isfinite(savedMonitor)?static_cast<float>(juce::jlimit(-18.0,18.0,savedMonitor)):0.0f);
    monitorLabel.setText(u("Giọng tai nghe"),juce::dontSendNotification);
    slider(monitorVocal,-18,18,.5);monitorVocal.setTextValueSuffix(" dB");
    monitorVocal.setValue(e.monitorVocalDb.load(),juce::dontSendNotification);
    e.referenceVocalDb=float(juce::jlimit(-6.0,6.0,settings->getDoubleValue("live2024VocalDb",0.0)));
    e.referenceBeatBalance=float(juce::jlimit(0.0,1.5,settings->getDoubleValue("live2024BeatBalance",.8)));
    monitorVocal.onValueChange=[this]{
        if(owner.engine.live2024Active()){
            const auto value=juce::jlimit(-6.0,6.0,monitorVocal.getValue());
            owner.engine.referenceVocalDb=float(value);
            owner.settings()->setValue("live2024VocalDb",value);
            return;
        }
        owner.engine.monitorVocalDb.store(static_cast<float>(monitorVocal.getValue()));
        owner.settings()->setValue("v3OnlyMonitorDb",monitorVocal.getValue());
    };
    musicLabel.setText(u("Âm lượng nhạc"),juce::dontSendNotification);micLabel.setText(u("Gain micro"),juce::dontSendNotification);offset.setFont(juce::Font(36,juce::Font::bold));offset.setJustificationType(juce::Justification::centred);key.setJustificationType(juce::Justification::centred);status.setMultiLine(true);status.setReadOnly(true);status.setScrollbarsShown(true);
    followSections.setButtonText(u("Tự theo chuyển tông trong bài"));
    followSections.setToggleState(settings->getBoolValue("liveFollowSections",true),juce::dontSendNotification);
    followSections.onClick=[this]{sendKey();};
    autoKey.setButtonText(u("Tự dò tone → Antares"));autoKey.setToggleState(settings->getBoolValue("liveAutoKey",true),juce::dontSendNotification);autoKey.onClick=[this]{forceToneSend=true;sendKey();};
    keySelect.addItemList({"C","C# / Db","D","D# / Eb","E","F","F# / Gb","G","G# / Ab","A","A# / Bb","B"},1);keySelect.setSelectedId(settings->getIntValue("liveManualKey",1),juce::dontSendNotification);scaleSelect.addItem("Major",1);scaleSelect.addItem("Minor",2);scaleSelect.setSelectedId(settings->getIntValue("liveManualScale",1),juce::dontSendNotification);keySelect.onChange=[this]{sendKey();};scaleSelect.onChange=[this]{sendKey();};
    // Reopen on V3, never retry an unstable third-party project on launch.
    e.monitor=restoreMic;
    if(live2024Installed){
        auto log=live2024LocalFile.getSiblingFile("HAT-LIVE-2024.log");
        if(log.existsAsFile()&&log.getSize()<65536)
            projectNotice(u("V3 đang chạy · xem lần nạp PJ trước"),log.loadFileAsString());
        else projectNotice(u("Đã lưu project · chưa bật PJ"),u("Chọn HÁT LIVE để kiểm tra 20 ô plugin."));
    }
    browser.navigate(settings->getValue("liveURL","https://www.youtube.com/"));timerCallback();startTimerHz(10);
}
bool KaraokePage::canSwitchLive2024(){
    auto& e=owner.engine;
    if(!loadingLive2024&&!owner.isBusy()&&!e.isEqListening()&&!e.isRecording()&&!e.isPlaying())return true;
    if(!loadingLive2024)projectNotice(u("Chưa thể đổi preset"),u("Dừng phát, thu hoặc cân chỉnh trước khi đổi preset."),true);
    return false;
}
void KaraokePage::rememberLive2024(bool enable){
    auto* settings=owner.settings();
    settings->setValue("live2024AutoStartVerified",enable);
    settings->saveIfNeeded();
}
void KaraokePage::showRack(){
    if(!rack)return;
    if(!rackWindow)rackWindow=std::make_unique<RackWindow>(*rack,owner.engine,[this](RackView& view){
        view.setVocalDb=[this](double db){monitorVocal.setValue(db,juce::sendNotificationSync);};
        view.setBeat=[this](double gain){music.setValue(gain,juce::sendNotificationSync);};
    });
    rackWindow->setVisible(true);
    rackWindow->toFront(true);
}
void KaraokePage::projectNotice(const juce::String& title,const juce::String& detail,bool failure){
    projectState.accent=failure?studiocards::warnColour:loadingLive2024?studiocards::busyColour:studiocards::okColour;
    projectState.repaint();
    projectState.setText(title,juce::dontSendNotification);
    if(live2024Report!=detail){
        live2024Report=detail;
        projectCards.setReport(detail,title);
        projectCards.setSize(274,projectCards.heightFor(274));
        projectList.setViewPosition(0,0);
        if((loadingLive2024||failure)&&live2024Installed){
            const auto log=live2024LocalFile.getSiblingFile("HAT-LIVE-2024.log");
            log.getParentDirectory().createDirectory();
            log.replaceWithText(title+"\n"+detail);
        }
    }
    if(failure){expandedProject=true;sidebar.setViewPosition(0,0);}
    resized();
}
void KaraokePage::cancelLoad(){
    pendingProject.reset();loadingLive2024=false;
    projectNotice(u("Đã huỷ nạp PJ"),live2024Report);
}
void KaraokePage::useInstalledLive2024(){
    if(!canSwitchLive2024())return;
    if(owner.engine.resumeParkedProject()){
        hasLive2024Slots=true;forceToneSend=true;
        projectNotice(u("HÁT LIVE · đã nạp 20/20"),live2024Report);
        owner.status(u("Đang hát qua HÁT LIVE (dùng lại plugin đã nạp)."));
        return;
    }
    loadingLive2024=true;
    rememberLive2024(false);
    expandedProject=false;projectFraction=0;
    sidebar.setViewPosition(0,0);
    projectNotice(u("Đang mở HÁT LIVE · 0/20"),u("Đang khởi động tiến trình plugin…"));
    auto& e=owner.engine;
    pendingProject=std::make_unique<ProjectHost>();
    if(!pendingProject->start(live2024LocalFile,e.rate(),e.blockSize())){
        pendingProject.reset();loadingLive2024=false;
        projectNotice(u("Không khởi động được PJ"),u("Kiểm tra bộ cài Vocal Studio."),true);
    }
}
void KaraokePage::updateProject(){
    auto& e=owner.engine;
    if(e.referenceEnabled.load()){
        auto active=e.pollProject();
        if(!active.active){
            e.monitor=false;e.disableLive2024();hasLive2024Slots=false;
            forceToneSend=true;rememberLive2024(false);
            projectNotice(active.title,active.detail+u("\nĐã về V3 và tắt mic."),true);
        }else e.toneLinkStatus=active.tone;
    }
    if(!pendingProject)return;
    auto result=pendingProject->poll();
    projectFraction=result.done/20.;
    if(result.loading){
        if(result.title!=projectState.getText()||result.detail!=live2024Report)
            projectNotice(result.title,result.detail);
        return;
    }
    loadingLive2024=false;
    if(result.active&&!owner.isBusy()&&e.activateProject(std::move(pendingProject))){
        hasLive2024Slots=true;forceToneSend=true;
        live2024LocalFile.getSiblingFile("HAT-LIVE-2024.log").replaceWithText(result.title+"\n"+result.detail);
        projectNotice(result.title,result.detail);
        owner.status(u("Đang hát qua HÁT LIVE."));
    }else{
        pendingProject.reset();
        if(result.active)result.title=u("Dừng thu và kiểm tra sound card rồi nạp lại.");
        projectNotice(result.title,result.detail,true);
        owner.status(result.title);
    }
}
void KaraokePage::installLive2024(){
    live2024Chooser=std::make_unique<juce::FileChooser>(u("Chọn project (.cpr)"),juce::File{},"*.cpr");
    auto safe=juce::Component::SafePointer<KaraokePage>(this);
    live2024Chooser->launchAsync(juce::FileBrowserComponent::openMode|juce::FileBrowserComponent::canSelectFiles,
        [safe](const juce::FileChooser& chooser){
            if(!safe)return;
            const auto project=chooser.getResult();
            if(!project.existsAsFile()||!safe->canSwitchLive2024())return;
            safe->projectNotice(u("Đang kiểm tra project…"),project.getFileName());
            juce::MessageManager::callAsync([safe,project]{
                if(!safe||!safe->canSwitchLive2024())return;
                juce::MemoryBlock bytes;
                if(project.getSize()<=0||project.getSize()>64*1024*1024||!project.loadFileAsData(bytes)||
                   !live2024::parse(std::span(static_cast<const std::uint8_t*>(bytes.getData()),bytes.getSize()))){
                    safe->projectNotice(u("Project không khớp"),u("Chọn đúng HÁT LIVE 2024.cpr có đủ 20 ô."),true);
                    return;
                }
                const auto& cached=safe->live2024LocalFile;
                if(cached!=project&&(!cached.getParentDirectory().createDirectory().wasOk()||
                                    !cached.replaceWithData(bytes.getData(),bytes.getSize()))){
                    safe->projectNotice(u("Không lưu được dự án"),u("Kiểm tra quyền ghi thư mục Presets."),true);
                    return;
                }
                safe->live2024Installed=true;
                safe->owner.engine.discardParkedProject();
                safe->useInstalledLive2024();
            });
        });
}
void KaraokePage::applyProVoice(){
    // One tap: V4 room plus the fitted colour. Every value stays on its own
    // slider, so the singer can adjust from here or go back with Màu gốc and
    // Đặt lại vang V4. Auto-Tune settings are not touched.
    if(owner.engine.live2024Active()&&!canSwitchLive2024())return;
    chooseVocalStyle(true);
    const vocal::ProVoiceRoom pro;
    const std::pair<const char*,float> rooms[]{
        {"long",pro.longPercent},{"tail",pro.tailSeconds},{"echo",pro.echoPercent},{"short",pro.shortPercent},
        {"glue",pro.gluePercent},{"width",pro.widthPercent},{"duck",pro.duckPercent},{"predelay",pro.preDelayMs},
        {"echoTime",pro.echoMs},{"echoRepeat",pro.echoRepeatPercent}};
    for(auto& row:room)for(const auto& [name,value]:rooms)if(row.property==name)row.slider.setValue(value,juce::sendNotificationSync);
    const auto colour=vocal::proVoiceTone();
    const float values[]{colour.lowDb,colour.bodyDb,colour.frontDb,colour.clearDb,colour.sweet*100.f,colour.smooth*100.f,colour.doubled*100.f};
    static_assert(std::size(values)==std::tuple_size<decltype(tone)>::value);
    for(size_t i=0;i<tone.size();++i)tone[i].slider.setValue(values[i],juce::sendNotificationSync);
    owner.settings()->saveIfNeeded();
    owner.status(u("Giọng thợ: V4, giữ thân giọng, giảm gắt nhẹ và đuôi vang vừa. Không đổi Auto-Tune."));
}
void KaraokePage::updateRoomTitle(){
    const auto name=useV4?"V4":"V3";
    roomToggle.setButtonText(u("Vang ")+name+u(roomVisible?"  ·  Thu gọn":"  ·  Chỉnh thêm"));
    resetRoom.setButtonText(u("Đặt lại vang ")+name);
}
void KaraokePage::chooseVocalStyle(bool four){
    if(pendingProject)cancelLoad();
    if(owner.engine.live2024Active()){
        if(!canSwitchLive2024())return;
        hasLive2024Slots=false;
        projectNotice(u("V3 đang chạy · PJ tạm tắt, bật lại không cần nạp"),live2024Report);
        owner.engine.disableLive2024(true);
        forceToneSend=true;
        resized();
        owner.status(u("Đã về V3."));
    }
    if(live2024Installed)rememberLive2024(false);
    selectStyle(four);
}
void KaraokePage::selectStyle(bool four){
    // Restore only the selected bank. No notifications or writes to the other one.
    useV4=four;
    for(auto& row:room){
        row.slider.setDoubleClickReturnValue(true,row.defaults[four]);
        row.slider.setValue(row.targets[four]->load()*row.scale,juce::dontSendNotification);
    }
    const auto tonePrefix=juce::String(four?"liveTone4.":"liveTone3.");
    for(auto& row:tone){
        const auto saved=owner.settings()->getDoubleValue(tonePrefix+row.property,0.);
        row.slider.setValue(std::isfinite(saved)?juce::jlimit(row.slider.getMinimum(),row.slider.getMaximum(),saved):0.,juce::dontSendNotification);
        row.target->store(static_cast<float>(row.slider.getValue()/row.scale));
    }
    selectV3.setToggleState(!four,juce::dontSendNotification);
    selectV4.setToggleState(four,juce::dontSendNotification);
    updateRoomTitle();
    owner.engine.useV4.store(four);
    owner.settings()->setValue("liveVoiceVersion",four?4:3);
}
KaraokePage::~KaraokePage(){stopTimer();auto* p=owner.settings();p->setValue("liveTranspose",owner.engine.liveMusic->semitones());p->setValue("v3OnlyBackingGain",owner.engine.liveMusic->gain.load());p->setValue("liveMonitor",owner.engine.monitor.load());p->setValue("liveInputChannel",owner.engine.inputChannel.load());p->setValue("liveFollowSections",followSections.getToggleState());p->setValue("liveAutoKey",autoKey.getToggleState());p->setValue("liveManualKey",keySelect.getSelectedId());p->setValue("liveManualScale",scaleSelect.getSelectedId());if(browser.address().startsWith("https://"))p->setValue("liveURL",browser.address());}
void KaraokePage::change(int step){auto& m=*owner.engine.liveMusic;m.setSemitones(m.semitones()+step);sendKey();timerCallback();}
void KaraokePage::sendKey(){
    auto& e=owner.engine;auto& music=*e.liveMusic;auto source=music.key();
    if(e.toneResend.exchange(false))forceToneSend=true;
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
    if(!ad&& (note!=lastKey||minor!=lastMinor||lastPlugin!=e.pluginInstance()||lastReference!=e.live2024Active()||forceToneSend)){
        const auto sent=e.setLiveSongKey(note,minor);
        lastPlugin=e.pluginInstance();lastReference=e.live2024Active();lastKey=note;lastMinor=minor;forceToneSend=false;
        if(sent.failed())owner.status(sent.getErrorMessage());
    }
    const auto text=changing?u("Chuyển tông · chờ xác nhận…"):note<0?u("Đang nghe nhạc để dò tone…"):
        (follow?u("Đang theo tông "):automatic?u("Giữ tông "):u("Chọn tay "))+juce::String(vocal::noteName(60+note))+(minor?" minor":" major");
    key.setText(ad?u("Quảng cáo · không gửi tone mới"):text,juce::dontSendNotification);
}
void KaraokePage::timerCallback(){updateProject();if(!isVisible())return;auto& e=owner.engine;const auto names=e.inputNames();if(input.getNumItems()!=names.size()||(names.size()>0&&input.getItemText(0)!=names[0])){input.clear(juce::dontSendNotification);input.addItemList(names,1);}if(!names.isEmpty()&&e.inputChannel.load()>=names.size())e.inputChannel=0;input.setSelectedItemIndex(e.inputChannel.load(),juce::dontSendNotification);sendKey();const int n=e.liveMusic->semitones();offset.setText((n>0?"+":"")+juce::String(n)+u(" bán âm"),juce::dontSendNotification);down.setEnabled(n>-12);up.setEnabled(n<12);keySelect.setEnabled(!autoKey.getToggleState());scaleSelect.setEnabled(!autoKey.getToggleState());record.setButtonText(e.isRecording()?u("Dừng thu giọng"):u("Thu giọng"));
    if(!micGain.isMouseButtonDown())micGain.setValue(e.inputDb.load(),juce::dontSendNotification);
    const bool micOn=e.monitor.load();
    const bool useReference=e.live2024Active();
    if(useReference!=lastReferenceSlider){
        if(lastReferenceSlider&&!useReference&&e.referenceFaulted()){
            owner.engine.monitor=false;
            rememberLive2024(false);
            owner.status(u("Plugin PJ bị ngắt. Mic đã tắt, kiểm tra plugin trước khi hát tiếp."));
        }
        lastReferenceSlider=useReference;
        resized();
        monitorVocal.setRange(useReference?-6:-18,useReference?6:18,.5);
        monitorLabel.setText(u(useReference?"Độ nổi giọng":"Giọng tai nghe"),juce::dontSendNotification);
    }
    if(!monitorVocal.isMouseButtonDown())monitorVocal.setValue(useReference?e.referenceVocalDb.load():e.monitorVocalDb.load(),juce::dontSendNotification);
    referencePlugins.setEnabled(hasLive2024Slots);
    openAntares.setEnabled(hasLive2024Slots);
    live2024Button.setToggleState(useReference,juce::dontSendNotification);
    installLive2024Button.setVisible(live2024Installed);
    selectV3.setToggleState(!useReference&&!useV4,juce::dontSendNotification);
    selectV4.setToggleState(!useReference&&useV4,juce::dontSendNotification);
    const bool shift=e.liveFormantEnabled.load();
    formantSwitch.setEnabled(!useReference);
    if(!music.isMouseButtonDown())music.setValue(useReference?e.referenceBeatBalance.load():e.liveMusic->gain.load(),juce::dontSendNotification);
    formantSwitch.setButtonText(u(shift?"Đổi chất giọng: BẬT":"Đổi chất giọng: TẮT"));
    formantSwitch.setColour(juce::TextButton::buttonColourId,juce::Colour(shift?0xff176156:0xff2a3544));
    const auto onColour=juce::Colour(0xff69ddc3),offColour=juce::Colour(0xffadb9ca);
    const auto processed=e.monitorVocalPeak.load(),wet=e.monitorEffectsPeak.load();
    const auto frames=e.liveVstFrames.load();
    const bool inUse=e.liveVstReady.load()&&frames>previousFrames&&micOn&&e.inputPresent.load();
    previousFrames=frames;
    const auto levelState=useReference?u("PJ · Đã nạp đủ 20 ô plugin"):!e.liveVstReady.load()?u("Cân giọng nội bộ · VST3 chưa nạp"):
        inUse?u("Live Level VST3 · đang xử lý mic"):u("Live Level VST3 · đã nạp");
    levelLabel.setText(levelState,juce::dontSendNotification);
    levelLabel.setColour(juce::Label::textColourId,inUse?onColour:offColour);
    const auto micText=processed>.001f?u("Giọng có tín hiệu"):u("Chờ tiếng hát");
    const auto wetText=wet>.001f?u("Vang có tín hiệu"):u("Vang chờ tiếng");
    liveSignal.setText(!micOn?u(useReference?"Bật mic để nghe HÁT LIVE":useV4?"Bật mic để nghe V4 qua tai nghe":"Bật mic để nghe V3 qua tai nghe"):
        !e.inputPresent.load()?u("Kiểm tra ngõ mic trong Sound card"):micText+"  |  "+wetText,juce::dontSendNotification);
    followSections.setEnabled(autoKey.getToggleState()&&!owner.isBusy());
    mic.setButtonText(micOn?u("Mic: BẬT · Tắt"):u("Mic: TẮT · Bật"));
    mic.setColour(juce::TextButton::buttonColourId,micOn?juce::Colour(0xff19564e):juce::Colour(0xff2a3544));
    autoKey.setButtonText(autoKey.getToggleState()?u("Tự dò tone: ĐANG BẬT"):u("Tự dò tone: ĐANG TẮT"));
    auto tuneText=useReference?e.toneLinkStatus:!e.pluginInstance()?u("Auto-Tune: CHƯA NẠP"):
        e.isPluginBypassed()?(e.isWaitingForAntaresKey()?u("Auto-Tune: TẠM NGẮT · chờ tone"):u("Auto-Tune: TẮT (bypass)")):
        micOn?u("Auto-Tune: ĐANG BẬT"):u("Auto-Tune: BẬT · mic đang tắt");
    antaresState.setText(tuneText,juce::dontSendNotification);
    antaresState.setColour(juce::Label::textColourId,useReference||(e.pluginInstance()&&!e.isPluginBypassed())?onColour:offColour);
    refreshLatency.setEnabled(!owner.isBusy()&&!e.monitor.load()&&!e.isRecording()&&!e.isPlaying()&&!e.isEqListening()&&e.pluginInstance());
    if(!useReference)e.updateInstalledAmbience();
    auto info=e.karaokeLatencySummary();
    const auto liveFxStatus=[&](vocal::VendorVocalRack::Slot slot,const char* name){
        return u(name)+(e.livePluginActive(slot)?u(": ĐÃ NẠP"):
            e.livePluginFound(slot)?u(": thấy, chưa nạp · nội bộ"):u(": không thấy · nội bộ"));
    };
    if(useReference)info+=u("\nĐang dùng chuỗi HÁT LIVE. Các thanh V3 không chồng vào.");
    else info+="\n"+liveFxStatus(vocal::VendorVocalRack::ColorEq,"Pro-Q 3 (EQ)");
    if(!useReference){
    info+="\n"+liveFxStatus(vocal::VendorVocalRack::Saturation,"Saturn 2 (màu ấm)");
    info+="\n"+liveFxStatus(vocal::VendorVocalRack::Compressor,"Pro-C 2 (nén)");
    info+="\n"+liveFxStatus(vocal::VendorVocalRack::DeEsser,"Pro-DS (giảm xì)");
    info+="\n"+liveFxStatus(vocal::VendorVocalRack::ShortRoom,"Pro-R (phòng)");
    info+="\n"+liveFxStatus(vocal::VendorVocalRack::LongRoom,"Pro-R (đuôi vang)");
    info+="\n"+liveFxStatus(vocal::VendorVocalRack::Echo,"Timeless 2 (echo)");
    }

    if(detailsVisible&&!useReference)info+="\n"+e.deviceSummary(false)+"\n"+e.pluginName()+"\n"+e.toneLinkStatus;
    micLabel.setFont(12);micLabel.setText("Mic "+juce::String(vocal::gainToDb(e.inputPeak.load()),0)+" dBFS",juce::dontSendNotification);
    if(e.inputClipped.load())info+=u("\n\nMIC CLIP: giảm núm gain trên UPod Pro. Méo do quá tải đầu vào không thể sửa hoàn toàn bằng phần mềm.");
    if(browser.error().isNotEmpty())info+="\nYouTube: "+browser.error();if(browser.advertisement())info+=u("\nĐang phát quảng cáo · tạm chờ dò tone bài.");
    if(detailsVisible)info+=u("\n\nTai nghe phát giọng đã xử lý. File WAV lưu giọng gốc.\n\n")+owner.userStatus();
    if(!detailsVisible&&owner.userStatus().isNotEmpty())info+="\n"+owner.userStatus();
    if(status.getText()!=info)status.setText(info,false);
    repaint();
}
void KaraokePage::resized(){const int w=getWidth(),h=getHeight(),x=w-310;title.setBounds(20,12,w-330,40);takes.setBounds(w-190,18,170,30);back.setBounds(20,66,40,32);home.setBounds(68,66,90,32);search.setBounds(168,66,x-282,32);open.setBounds(x-104,66,94,32);browser.setBounds(20,110,x-30,h-130);sidebar.setBounds(x,64,300,h-80);
    const int sx=0;int y=0;
    const bool pj=owner.engine.live2024Active();
    selectV4.setVisible(false);proVoice.setVisible(false);
    selectV3.setBounds(sx,y,104,33);live2024Button.setBounds(sx+110,y,180,33);y+=40;
    const bool notice=projectState.getText().isNotEmpty();
    projectState.setVisible(notice);projectList.setVisible(notice&&expandedProject);
    projectDetails.setVisible(notice);cancelProject.setVisible(loadingLive2024);
    projectProgress.setVisible(loadingLive2024);
    live2024Button.setEnabled(!loadingLive2024);installLive2024Button.setEnabled(!loadingLive2024);
    record.setEnabled(!loadingLive2024||owner.engine.isRecording());
    devices.setEnabled(!loadingLive2024);
    if(notice){
        projectState.setBounds(0,y,290,48);y+=50;
        if(loadingLive2024){projectProgress.setBounds(0,y,290,18);y+=23;}
        projectDetails.setButtonText(u(expandedProject?"Thu gọn báo cáo":"Xem báo cáo plugin"));
        projectDetails.setBounds(0,y,loadingLive2024?180:290,28);
        cancelProject.setBounds(186,y,104,28);y+=32;
        if(expandedProject){projectList.setBounds(0,y,290,330);y+=336;}
    }
    devices.setBounds(sx,y,140,32);mic.setBounds(sx+146,y,144,32);y+=36;
    levelLabel.setBounds(sx,y,290,21);y+=21;
    liveSignal.setBounds(sx,y,290,22);y+=26;
    monitorLabel.setBounds(sx,y,108,29);monitorVocal.setBounds(sx+108,y,182,29);y+=34;
    musicLabel.setBounds(sx,y,112,26);music.setBounds(sx+112,y,178,26);y+=36;
    installLive2024Button.setVisible(live2024Installed);
    if(live2024Installed){installLive2024Button.setBounds(sx,y,290,30);y+=36;}
    openRack.setVisible(hasLive2024Slots);
    if(hasLive2024Slots){openRack.setBounds(sx,y,290,36);y+=42;}
    referencePlugins.setVisible(hasLive2024Slots);
    if(hasLive2024Slots){referencePlugins.setBounds(sx,y,290,32);y+=38;}
    openAntares.setVisible(hasLive2024Slots);
    if(hasLive2024Slots){openAntares.setBounds(sx,y,290,32);y+=38;}
    for(auto* c:std::initializer_list<juce::Component*>{&formantSwitch,&toneTitle,&toneReset,&roomToggle})c->setVisible(!pj);
    for(auto& row:tone){row.label.setVisible(!pj);row.slider.setVisible(!pj);}
    for(auto& row:room){row.label.setVisible(false);row.slider.setVisible(false);}
    resetRoom.setVisible(false);
    if(!pj){
    formantSwitch.setBounds(sx,y,290,32);y+=36;
    toneTitle.setBounds(sx,y,190,24);toneReset.setBounds(sx+196,y,94,24);y+=28;
    for(auto& row:tone){row.label.setBounds(sx,y,108,28);row.slider.setBounds(sx+108,y,182,28);y+=31;}
    y+=6;
    for(size_t i=0;i<room.size();++i){
        auto& row=room[i];
        if(i==3){roomToggle.setBounds(sx,y,290,30);y+=36;}
        const bool visible=i<3||roomVisible;
        row.label.setVisible(visible);row.slider.setVisible(visible);
        if(visible){row.label.setBounds(sx,y,108,28);row.slider.setBounds(sx+108,y,182,28);y+=31;}
    }
    resetRoom.setVisible(roomVisible);
    if(roomVisible){resetRoom.setBounds(sx,y,290,30);y+=38;}
    }
    record.setBounds(sx,y,290,31);y+=36;
    key.setBounds(sx,y,290,26);y+=28;antaresState.setBounds(sx,y,290,26);y+=32;
    showDetails.setBounds(sx,y,290,30);y+=36;
    for(auto* c:std::initializer_list<juce::Component*>{
        &down,&up,&reset,&antares,&loadPlugin,&fixTune,&redetectTone,&refreshLatency,
        &offset,&micLabel,&micGain,&keySelect,&scaleSelect,&autoKey,&input,
        &followSections})c->setVisible(detailsVisible);
    if(pj)for(auto* c:std::initializer_list<juce::Component*>{&antares,&loadPlugin,&fixTune,&refreshLatency,&micGain})c->setVisible(false);
    if(!detailsVisible){
        status.setBounds(sx,y,290,252);controls.setSize(290,y+260);return;
    }
    input.setBounds(sx,y,290,28);y+=34;if(!pj){refreshLatency.setBounds(sx,y,290,30);y+=36;}offset.setBounds(sx,y,290,48);y+=58;down.setBounds(sx,y,140,52);up.setBounds(sx+150,y,140,52);y+=62;reset.setBounds(sx+50,y,190,30);y+=40;autoKey.setBounds(sx,y,290,26);y+=29;followSections.setBounds(sx,y,290,26);y+=31;keySelect.setBounds(sx,y,140,28);scaleSelect.setBounds(sx+150,y,140,28);y+=37;
    if(pj){
        micLabel.setBounds(sx,y,130,27);redetectTone.setBounds(sx+140,y,150,30);y+=38;
        status.setBounds(sx,y,290,340);controls.setSize(290,y+346);return;
    }
    micLabel.setBounds(sx,y,105,27);micGain.setBounds(sx+105,y,185,27);y+=32;
    fixTune.setBounds(sx,y,190,36);redetectTone.setBounds(sx+198,y,92,36);y+=44;loadPlugin.setBounds(sx,y,165,30);antares.setBounds(sx+173,y,117,30);y+=39;status.setBounds(sx,y,290,340);controls.setSize(290,y+346);}
void KaraokePage::paint(juce::Graphics& g){g.fillAll(juce::Colour(0xff10151e));g.setColour(juce::Colour(0xff222c3a));g.drawVerticalLine(getWidth()-322,64,static_cast<float>(getHeight()-20));}
