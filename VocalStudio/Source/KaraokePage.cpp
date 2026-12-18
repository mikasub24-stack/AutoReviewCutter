#include "KaraokePage.h"
namespace {juce::String u(const char* s){return juce::String::fromUTF8(s);}}
KaraokePage::KaraokePage(StudioMain& main):owner(main),browser(main.engine.liveMusic){
    auto& e=owner.engine;auto* settings=owner.settings();e.liveMode=true;e.liveMusic->setSemitones(settings->getIntValue("liveTranspose",0));e.liveMusic->gain=static_cast<float>(settings->getDoubleValue("liveMusicGain",.7));e.monitor=settings->getBoolValue("liveMonitor",false);e.inputChannel=juce::jmax(0,settings->getIntValue("liveInputChannel",0));
    for(juce::Component* c:std::initializer_list<juce::Component*>{&browser,&search,&open,&back,&home,&down,&up,&reset,&advanced,&devices,&fx,&antares,&loadPlugin,&mic,&record,&softReverb,&clearReverb,&fxEnable,&autoEq,&polish,&fixTune,&redetectTone,&refreshLatency,&loadRack,&title,&offset,&key,&status,&musicLabel,&micLabel,&reverbLabel,&delayLabel,&noiseLabel,&antaresState,&monitorLabel,&fxTitle,&colorLabel,&smoothLabel,&tailLabel,&shortRoomLabel,&returnsLabel,&shortRoom,&bodyLabel,&nasalLabel,&edgeLabel,&lofiLabel,&essLabel,&body,&nasal,&edge,&lofi,&ess,&comp,&compLabel,&compReading,&airLabel,&unmudLabel,&glueLabel,&spreadLabel,&distanceLabel,&air,&unmud,&glue,&spread,&distance,&modernRoom,&eqReady,&color,&smooth,&tail,&music,&micGain,&reverb,&delay,&noise,&monitorVocal,&keySelect,&scaleSelect,&autoKey,&fastMonitor})addAndMakeVisible(c);
    addAndMakeVisible(sidebar);sidebar.setViewedComponent(&controls,false);sidebar.setScrollBarsShown(true,false);
    for(juce::Component* c:std::initializer_list<juce::Component*>{&down,&up,&reset,&devices,&fx,&antares,&loadPlugin,&mic,&record,&softReverb,&clearReverb,&fxEnable,&autoEq,&polish,&fixTune,&redetectTone,&refreshLatency,&loadRack,&offset,&key,&status,&musicLabel,&micLabel,&reverbLabel,&delayLabel,&noiseLabel,&antaresState,&monitorLabel,&fxTitle,&colorLabel,&smoothLabel,&tailLabel,&shortRoomLabel,&returnsLabel,&shortRoom,&bodyLabel,&nasalLabel,&edgeLabel,&lofiLabel,&essLabel,&body,&nasal,&edge,&lofi,&ess,&comp,&compLabel,&compReading,&airLabel,&unmudLabel,&glueLabel,&spreadLabel,&distanceLabel,&air,&unmud,&glue,&spread,&distance,&modernRoom,&eqReady,&color,&smooth,&tail,&music,&micGain,&reverb,&delay,&noise,&monitorVocal,&keySelect,&scaleSelect,&autoKey,&input,&fastMonitor})controls.addAndMakeVisible(c);
    for(juce::Component* c:std::initializer_list<juce::Component*>{&v3Preset,&showDetails,&liveSignal,&rackResult,&v3Label,&rideLabel,&v3Color,&ride,&followSections})
        controls.addAndMakeVisible(c);
    input.setTextWhenNothingSelected(u("Ngõ micro"));input.onChange=[this]{owner.engine.inputChannel=input.getSelectedItemIndex();};
    title.setText(u("VOCAL STUDIO  /  HÁT VỚI YOUTUBE"),juce::dontSendNotification);title.setFont(juce::Font(22,juce::Font::bold));title.setColour(juce::Label::textColourId,juce::Colour(0xff6fe1c7));
    auto button=[](juce::TextButton& b,const char* text,std::function<void()> action){b.setButtonText(u(text));b.onClick=std::move(action);};
    button(open,"Mở / Tìm",[this]{browser.navigate(search.getText());});button(back,"←",[this]{browser.back();});button(home,"YouTube",[this]{browser.home();});search.setTextToShowWhenEmpty(u("Dán link YouTube hoặc nhập tên bài karaoke…"),juce::Colour(0xff8290a3));search.onReturnKey=[this]{browser.navigate(search.getText());};
    button(down,"−½ cung",[this]{change(-1);});button(up,"+½ cung",[this]{change(1);});button(reset,"Về tone gốc",[this]{owner.engine.liveMusic->setSemitones(0);sendKey();});down.setColour(juce::TextButton::buttonColourId,juce::Colour(0xff19564e));up.setColour(juce::TextButton::buttonColourId,juce::Colour(0xff19564e));
    button(advanced,"Studio nâng cao",[this]{leave();});button(devices,"Sound card",[this]{owner.openSoundCard();});button(fx,"Menu vang / verb / FX",[this]{owner.showVocalTools();});button(antares,"Mở Antares",[this]{owner.openAntaresEditor();});button(loadPlugin,"Chọn Antares VST3",[this]{owner.chooseAntaresPlugin();});button(mic,"Bật micro",[this]{auto& e=owner.engine;e.monitor=!e.monitor.load();});button(record,"Thu giọng",[this]{owner.record();});button(softReverb,"Vang ẩn",[this]{if(owner.isBusy())return;auto& e=owner.engine;e.fxBypass=false;e.shortReverb=.14f;e.reverb=.05f;e.delay=.02f;e.decaySeconds=1.2f;e.preDelayMs=25;e.damping=.7f;e.reverbDuck=.65f;if(!e.isRecording())owner.save();timerCallback();});
    button(v3Preset,"V3 · Giọng nổi",[this]{
        if(owner.isBusy())return;
        owner.engine.selectPreset(5);
        owner.status(u("V3 · Giữ gain mic và Auto-Tune. Giảm Màu V3 để nghe tự nhiên hơn. Nổi trên nhạc chỉ nâng giọng khi có beat."));
        if(!owner.engine.isRecording())owner.save();
        timerCallback();
    });
    button(showDetails,"Tùy chỉnh nâng cao",[this]{
        detailsVisible=!detailsVisible;
        showDetails.setButtonText(u(detailsVisible?"Ẩn tùy chỉnh":"Tùy chỉnh nâng cao"));
        resized();
    });
    v3Preset.setColour(juce::TextButton::buttonColourId,juce::Colour(0xff176156));
    v3Preset.setTooltip(u("Áp lại EQ, nén, màu giọng, vang và echo V3. Giữ gain mic, nhạc và Antares."));
    button(fxEnable,"FX đang bật",[this]{
        if(owner.isBusy())return;
        auto& e=owner.engine;e.fxBypass.store(!e.fxBypass.load());
        owner.status(e.fxBypass.load()?u("Đã tắt FX tích hợp để nghe A/B. Không đổi trạng thái Antares."):u("Đã bật FX tích hợp trên đường giọng."));
        timerCallback();
    });
    button(clearReverb,"Phòng thu",[this]{
        if(owner.isBusy())return;
        auto& e=owner.engine;
        e.fxBypass=false;
        e.v3Color=0;e.ride=0;e.preparedEq=true;
        e.leveling=.58f;e.threshold=-23.f;e.ratio=2.6f;e.makeup=1.4f;e.deEss=.38f;
        e.openRoom=true;e.shortReverb=.15f;e.reverb=.28f;e.delay=.12f;e.delayMs=230;e.delayFeedback=.25f;e.decaySeconds=1.9f;e.preDelayMs=33;e.damping=.63f;e.reverbDuck=.27f;
        owner.status(u("Phòng thu · EQ cắt sẵn, cân câu hát, nén và giảm xì. Vang ngắn/dài + echo; Auto-Tune giữ nguyên."));
        if(!e.isRecording())owner.save();timerCallback();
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
    button(polish,"Vocal studio · Mượt giọng",[this]{owner.showPolish();});
    button(autoEq,"Hát 1 bài → Cân EQ",[this]{owner.showAutoEq();});
    auto slider=[](juce::Slider& s,double lo,double hi,double step){s.setRange(lo,hi,step);s.setSliderStyle(juce::Slider::LinearHorizontal);s.setTextBoxStyle(juce::Slider::TextBoxRight,false,65,22);};slider(music,0,1.5,.01);music.setValue(e.liveMusic->gain.load(),juce::dontSendNotification);music.onValueChange=[this]{owner.engine.liveMusic->gain=static_cast<float>(music.getValue());};slider(micGain,-24,12,.1);micGain.setTextValueSuffix(" dB");micGain.setValue(e.inputDb.load(),juce::dontSendNotification);micGain.onValueChange=[this]{owner.engine.inputDb=static_cast<float>(micGain.getValue());};    slider(shortRoom,0,30,1);shortRoom.setTextValueSuffix(" %");
    shortRoom.onValueChange=[this]{if(!owner.isBusy()){const auto v=static_cast<float>(shortRoom.getValue()*.01);owner.engine.shortReverb=v;if(v>0)owner.engine.fxBypass=false;}};
    slider(reverb,0,40,1);reverb.setTextValueSuffix(" %");
    reverb.onValueChange=[this]{if(!owner.isBusy()){const auto v=static_cast<float>(reverb.getValue()*.01);owner.engine.reverb=v;if(v>0)owner.engine.fxBypass=false;}};
    slider(delay,0,30,1);delay.setTextValueSuffix(" %");
    delay.onValueChange=[this]{if(!owner.isBusy()){const auto v=static_cast<float>(delay.getValue()*.01);owner.engine.delay=v;if(v>0)owner.engine.fxBypass=false;}};
    fxTitle.setText(u("HIỆU ỨNG GIỌNG · KÉO ĐỂ CHỈNH"),juce::dontSendNotification);
    fxTitle.setFont(juce::Font(juce::FontOptions(14.0f,juce::Font::bold)));
    tailLabel.setText(u("Đuôi vang dài"),juce::dontSendNotification);
    slider(tail,.3,4,.1);tail.setTextValueSuffix(" s");
    tail.onValueChange=[this]{if(!owner.isBusy())owner.engine.decaySeconds=static_cast<float>(tail.getValue());};
    slider(color,0,100,1);color.setTextValueSuffix(" %");
    color.onValueChange=[this]{if(!owner.isBusy())owner.engine.studioColor=static_cast<float>(color.getValue()*.01);};
    slider(smooth,0,100,1);smooth.setTextValueSuffix(" %");
    smooth.onValueChange=[this]{if(!owner.isBusy())owner.engine.dynamicTame=static_cast<float>(smooth.getValue()*.01);};
    auto setupMix=[&](juce::Slider& control,std::atomic<float>& value){
        slider(control,0,100,1);control.setTextValueSuffix(" %");
        control.onValueChange=[this,s=&control,v=&value]{
            if(owner.isBusy())return;const auto level=static_cast<float>(s->getValue()*.01);
            v->store(level);if(level>0)owner.engine.fxBypass=false;
        };
    };
    setupMix(v3Color,e.v3Color);setupMix(ride,e.ride);
    v3Label.setText(u("Màu V3"),juce::dontSendNotification);
    rideLabel.setText(u("Nổi trên nhạc"),juce::dontSendNotification);
    v3Color.setTooltip(u("Giảm để giữ thêm màu giọng mộc. Không đổi cao độ."));
    ride.setTooltip(u("Tự nâng giọng khi bị nhạc lấn. Không thay mức nhạc."));
    setupMix(body,e.bodyLift);setupMix(nasal,e.nasalCut);setupMix(edge,e.edgeCut);
    setupMix(lofi,e.lofi);setupMix(ess,e.deEss);
    setupMix(air,e.air);setupMix(unmud,e.unmud);setupMix(glue,e.roomGlue);
    setupMix(spread,e.roomSpread);setupMix(distance,e.roomDistance);
    airLabel.setText(u("Sáng / Air"),juce::dontSendNotification);unmudLabel.setText(u("Bớt đục"),juce::dontSendNotification);
    glueLabel.setText(u("Vang quyện"),juce::dontSendNotification);
    spreadLabel.setText(u("Rộng phòng"),juce::dontSendNotification);distanceLabel.setText(u("Độ xa"),juce::dontSendNotification);
    slider(comp,0,100,1);comp.setTextValueSuffix(" %");
    comp.onValueChange=[this]{
        if(owner.isBusy())return;
        auto& e=owner.engine;
        const auto strength=static_cast<float>(comp.getValue()*.01);
        e.leveling=strength;
        e.ratio=1+strength*2.75f;
        e.threshold=-18-strength*8.f;
        e.makeup=2.4f*strength;
        if(strength>0)e.fxBypass=false;
    };
    eqReady.setButtonText(u("EQ cắt sẵn · bấm để so A/B"));
    eqReady.onClick=[this]{
        if(owner.isBusy())return;
        auto& e=owner.engine;e.preparedEq=eqReady.getToggleState();
        if(e.preparedEq.load())e.fxBypass=false;
        if(!e.isRecording())owner.save();
    };
    modernRoom.setButtonText(u("Vang Room / Studio mới"));
    modernRoom.onClick=[this]{if(owner.isBusy())return;owner.engine.openRoom=modernRoom.getToggleState();if(!owner.engine.isRecording())owner.save();};
    for(auto* control:{&v3Color,&ride,&shortRoom,&reverb,&delay,&tail,&color,&smooth,&noise,&body,&nasal,&edge,&lofi,&ess,&comp,&air,&unmud,&glue,&spread,&distance}){
        control->onDragEnd=[this]{if(!owner.isBusy()&&!owner.engine.isRecording())owner.save();};
    }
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
    musicLabel.setText(u("Âm lượng nhạc"),juce::dontSendNotification);micLabel.setText(u("Gain micro"),juce::dontSendNotification);reverbLabel.setText("Reverb",juce::dontSendNotification);delayLabel.setText("Delay",juce::dontSendNotification);offset.setFont(juce::Font(36,juce::Font::bold));offset.setJustificationType(juce::Justification::centred);key.setJustificationType(juce::Justification::centred);status.setMultiLine(true);status.setReadOnly(true);status.setScrollbarsShown(true);
    followSections.setButtonText(u("Tự theo chuyển tông trong bài"));
    followSections.setToggleState(settings->getBoolValue("liveFollowSections",true),juce::dontSendNotification);
    followSections.onClick=[this]{sendKey();};
    autoKey.setButtonText(u("Tự dò tone → Antares"));autoKey.setToggleState(settings->getBoolValue("liveAutoKey",true),juce::dontSendNotification);autoKey.onClick=[this]{forceToneSend=true;sendKey();};
    keySelect.addItemList({"C","C# / Db","D","D# / Eb","E","F","F# / Gb","G","G# / Ab","A","A# / Bb","B"},1);keySelect.setSelectedId(settings->getIntValue("liveManualKey",1),juce::dontSendNotification);scaleSelect.addItem("Major",1);scaleSelect.addItem("Minor",2);scaleSelect.setSelectedId(settings->getIntValue("liveManualScale",1),juce::dontSendNotification);keySelect.onChange=[this]{sendKey();};scaleSelect.onChange=[this]{sendKey();};
    browser.navigate(settings->getValue("liveURL","https://www.youtube.com/"));timerCallback();startTimerHz(10);
}
KaraokePage::~KaraokePage(){stopTimer();auto* p=owner.settings();p->setValue("liveTranspose",owner.engine.liveMusic->semitones());p->setValue("liveMusicGain",owner.engine.liveMusic->gain.load());p->setValue("liveMonitor",owner.engine.monitor.load());p->setValue("liveInputChannel",owner.engine.inputChannel.load());p->setValue("liveFollowSections",followSections.getToggleState());p->setValue("liveAutoKey",autoKey.getToggleState());p->setValue("liveManualKey",keySelect.getSelectedId());p->setValue("liveManualScale",scaleSelect.getSelectedId());if(browser.address().startsWith("https://"))p->setValue("liveURL",browser.address());}
void KaraokePage::leave(){if(owner.engine.isRecording()){owner.status(u("Dừng thu giọng trước khi chuyển Studio."));return;}browser.pause();owner.engine.liveMode=false;setVisible(false);owner.showQuickMode(false);}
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
void KaraokePage::timerCallback(){if(!isVisible())return;auto& e=owner.engine;e.liveMode=true;const auto names=e.inputNames();if(input.getNumItems()!=names.size()||(names.size()>0&&input.getItemText(0)!=names[0])){input.clear(juce::dontSendNotification);input.addItemList(names,1);}input.setSelectedItemIndex(e.inputChannel.load(),juce::dontSendNotification);sendKey();const int n=e.liveMusic->semitones();offset.setText((n>0?"+":"")+juce::String(n)+u(" bán âm"),juce::dontSendNotification);down.setEnabled(n>-12);up.setEnabled(n<12);keySelect.setEnabled(!autoKey.getToggleState());scaleSelect.setEnabled(!autoKey.getToggleState());record.setButtonText(e.isRecording()?u("Dừng thu giọng"):u("Thu giọng"));auto sync=[&](juce::Slider& s,double value){
        s.setEnabled(!owner.isBusy());
        if(!s.isMouseButtonDown())s.setValue(value,juce::dontSendNotification);
    };
    sync(v3Color,e.v3Color.load()*100);sync(ride,e.ride.load()*100);
    v3Preset.setEnabled(!owner.isBusy());
    const bool v3On=!e.fxBypass.load()&&e.v3Color.load()>0;
    v3Preset.setButtonText(u(v3On?"V3 Live · Đã bật":"Bật V3 Live"));
    const auto processed=e.monitorVocalPeak.load(),wet=e.monitorEffectsPeak.load();
    const auto micText=!e.monitor.load()?u("Mic trong app: Tắt"):
        (processed>.001f?u("Mic qua app: Có tiếng"):u("Mic qua app: Chờ tiếng"));
    const auto wetText=e.fxBypass.load()?u("FX: Tắt"):(wet>.001f?u("Vang: Có tín hiệu"):u("Vang: Chờ tiếng"));
    liveSignal.setText(micText+"  |  "+wetText,juce::dontSendNotification);
    const bool compLoaded=e.vendorCompressorActive(),essLoaded=e.vendorDeEsserActive();
    const bool eqLoaded=v3On&&e.vendorColorEqActive();
    juce::String rack=u("FX: ");
    if(e.fxBypass.load())rack+=u("Đang tắt");
    else if(!compLoaded&&!essLoaded&&!eqLoaded)rack+=u("Bộ có sẵn trong app");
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
    sync(shortRoom,e.shortReverb.load()*100);sync(reverb,e.reverb.load()*100);sync(delay,e.delay.load()*100);
    sync(tail,e.decaySeconds.load());sync(color,e.studioColor.load()*100);
    sync(smooth,e.dynamicTame.load()*100);sync(noise,e.noiseReduction.load()*100);
    sync(body,e.bodyLift.load()*100);sync(nasal,e.nasalCut.load()*100);sync(edge,e.edgeCut.load()*100);
    sync(lofi,e.lofi.load()*100);sync(ess,e.deEss.load()*100);sync(comp,e.leveling.load()*100);sync(air,e.air.load()*100);sync(unmud,e.unmud.load()*100);
    sync(glue,e.roomGlue.load()*100);sync(spread,e.roomSpread.load()*100);sync(distance,e.roomDistance.load()*100);
    modernRoom.setEnabled(!owner.isBusy());modernRoom.setToggleState(e.openRoom.load(),juce::dontSendNotification);
    eqReady.setEnabled(!owner.isBusy());eqReady.setToggleState(e.preparedEq.load(),juce::dontSendNotification);
    const bool micOn=e.monitor.load(),quick=e.fastKaraokeMonitor.load(),fxOn=!e.fxBypass.load();
    const auto onColour=juce::Colour(0xff69ddc3),offColour=juce::Colour(0xffadb9ca);
    auto indicator=[&](juce::Label& label,const char* name,bool enabled){
        label.setText(u(name)+(enabled?u(": BẬT"):u(": TẮT")),juce::dontSendNotification);
        label.setColour(juce::Label::textColourId,enabled?onColour:offColour);
    };
    mic.setButtonText(micOn?u("Mic: BẬT · Tắt"):u("Mic: TẮT · Bật"));
    mic.setColour(juce::TextButton::buttonColourId,micOn?juce::Colour(0xff19564e):juce::Colour(0xff2a3544));
    autoKey.setButtonText(autoKey.getToggleState()?u("Tự dò tone: ĐANG BẬT"):u("Tự dò tone: ĐANG TẮT"));
    fastMonitor.setToggleState(quick,juce::dontSendNotification);
    fastMonitor.setButtonText(quick?u("Ít trễ: BẬT (không nghe Antares)"):u("Ít trễ: TẮT (nghe Antares nếu bật)"));
    fx.setButtonText(u("Mở menu FX"));
    fxEnable.setButtonText(fxOn?u("FX: BẬT · Bấm để tắt"):u("FX: TẮT · Bấm để bật"));
    fxEnable.setColour(juce::TextButton::buttonColourId,fxOn?juce::Colour(0xff19564e):juce::Colour(0xff2a3544));
    fxEnable.setEnabled(!owner.isBusy());clearReverb.setEnabled(!owner.isBusy());softReverb.setEnabled(!owner.isBusy());
    const float wetLevel=e.monitorEffectsPeak.load();
    const bool active=wetLevel>.0001f;
    returnsLabel.setText(!micOn?u("Tín hiệu hiệu ứng: mic đang tắt"):
        !fxOn?u("Tín hiệu hiệu ứng: FX đang tắt"):
        active?u("Tín hiệu hiệu ứng: ")+juce::String(vocal::gainToDb(wetLevel),0)+" dBFS":
        u("Tín hiệu hiệu ứng: chưa có"),juce::dontSendNotification);
    returnsLabel.setColour(juce::Label::textColourId,active?onColour:offColour);
    indicator(shortRoomLabel,"Vang ngắn",fxOn&&e.shortReverb.load()>0);
    indicator(reverbLabel,"Vang dài",fxOn&&e.reverb.load()>0);
    indicator(delayLabel,"Echo",fxOn&&e.delay.load()>0);
    indicator(noiseLabel,"Lọc ồn",fxOn&&e.noiseReduction.load()>0);
    auto tuneText=!e.pluginInstance()?u("Auto-Tune: CHƯA NẠP"):
        quick?u("Auto-Tune: KHÔNG NGHE (ít trễ)"):
        e.isPluginBypassed()?(e.isWaitingForAntaresKey()?u("Auto-Tune: TẠM NGẮT · chờ tone"):u("Auto-Tune: TẮT (bypass)")):
        micOn?u("Auto-Tune: ĐANG BẬT"):u("Auto-Tune: BẬT · mic đang tắt");
    antaresState.setText(tuneText,juce::dontSendNotification);
    antaresState.setColour(juce::Label::textColourId,e.pluginInstance()&&!quick&&!e.isPluginBypassed()?onColour:offColour);
    juce::String info=u("Mở bài trên YouTube rồi hát. Mỗi lần bấm = 1 bán âm; tốc độ nhạc giữ nguyên.\n\n")+e.deviceSummary(false)+"\n\n"+e.pluginName()+"\n"+e.toneLinkStatus;
    indicator(bodyLabel,"Nổi giọng trầm",fxOn&&e.bodyLift.load()>0);
    indicator(nasalLabel,"Bớt giọng mũi",fxOn&&e.nasalCut.load()>0);
    indicator(edgeLabel,"Dịu giọng chua",fxOn&&e.edgeCut.load()>0);
    const bool externalComp=e.vendorCompressorActive();
    comp.setEnabled(!owner.isBusy()&&!externalComp);
    compLabel.setText(externalComp?u("Nén: Pro-C 2"):u("Nén / Cân giọng"),juce::dontSendNotification);
    compReading.setText(externalComp?u("Pro-C 2 đang xử lý nén"):(u("Nén hiện tại: ")+juce::String(e.gainReduction.load(),1)+u(" dB")),juce::dontSendNotification);
    ess.setEnabled(!owner.isBusy()&&!e.vendorDeEsserActive());
    indicator(essLabel,e.vendorDeEsserActive()?"Giảm xì: Pro-DS":"Giảm xì",fxOn&&(e.vendorDeEsserActive()||e.deEss.load()>0));
    indicator(lofiLabel,"Lo-fi",fxOn&&e.lofi.load()>0);
    indicator(colorLabel,"Màu ấm",fxOn&&e.studioColor.load()>0);
    indicator(smoothLabel,"Dịu gắt",fxOn&&e.dynamicTame.load()>0);
    refreshLatency.setEnabled(!owner.isBusy()&&!e.monitor.load()&&!e.isRecording()&&!e.isPlaying()&&!e.isEqListening()&&e.pluginInstance());
    info+="\n"+e.karaokeLatencySummary();
    info+=u("\nGiọng kiểm âm sau FX: ")+juce::String(vocal::gainToDb(e.monitorVocalPeak.load()),0)
        +u(" dBFS trước master. Núm Giọng tai nghe không đổi beat hay WAV gốc.");
    info+=u("\nMuốn giữ Auto-Tune: trong Antares chọn Live/Low Latency nếu có, tắt kiểm âm rồi bấm Cập nhật trễ Antares.");
    if(e.noiseReduction.load()>0)info+=u("\nLọc ồn nhẹ hạ nền lúc ngắt câu, không tách tiếng nói/quạt khi đang hát. WAV gốc không đổi.");
    if(e.fastKaraokeMonitor.load())info+=u("\nÍt trễ đang bật · giữ FX tích hợp; không nghe Auto-Tune. Tự dò vẫn có thể gửi Key/Scale.");
    if(e.monitor.load())info+=u("\nTắt kiểm âm trước khi đổi chế độ để tránh nhảy tiếng.");
    info+="\n\n"+owner.userStatus();
    micLabel.setFont(12);micLabel.setText("Mic "+juce::String(vocal::gainToDb(e.inputPeak.load()),0)+" dBFS",juce::dontSendNotification);
    if(e.inputClipped.load())info+=u("\n\nMIC CLIP: giảm núm gain trên UPod Pro. Méo do quá tải đầu vào không thể sửa hoàn toàn bằng phần mềm.");
    if(browser.error().isNotEmpty())info+="\nYouTube: "+browser.error();if(browser.advertisement())info+=u("\nĐang phát quảng cáo · tạm chờ dò tone bài.");
    info+=u("\n\nUPod Pro: Mic with DSP OFF · Mixing OFF. Tắt Direct Out khi kiểm âm phần mềm.\n\nThu giọng lưu WAV micro gốc; mở Studio để mix và xuất file.");if(status.getText()!=info)status.setText(info,false);repaint();
}
void KaraokePage::resized(){const int w=getWidth(),h=getHeight(),x=w-310;title.setBounds(20,12,w-330,40);advanced.setBounds(w-190,18,170,30);back.setBounds(20,66,40,32);home.setBounds(68,66,90,32);search.setBounds(168,66,x-282,32);open.setBounds(x-104,66,94,32);browser.setBounds(20,110,x-30,h-130);sidebar.setBounds(x,64,300,h-80);controls.setSize(290,2350);const int sx=0;int y=0;devices.setBounds(sx,y,140,30);mic.setBounds(sx+146,y,144,30);y+=38;
    monitorLabel.setBounds(sx,y,108,29);monitorVocal.setBounds(sx+108,y,182,29);y+=36;
    musicLabel.setBounds(sx,y,112,26);music.setBounds(sx+112,y,178,26);y+=30;
    record.setBounds(sx,y,290,31);y+=40;
    v3Preset.setBounds(sx,y,290,32);y+=37;
    liveSignal.setBounds(sx,y,290,26);y+=29;
    showDetails.setBounds(sx,y,290,30);y+=35;
    for(int n=0;n<controls.getNumChildComponents();++n){
        auto* c=controls.getChildComponent(n);
        const bool basic=c==&devices||c==&mic||c==&monitorLabel||c==&monitorVocal
            ||c==&musicLabel||c==&music||c==&record||c==&v3Preset||c==&showDetails||c==&liveSignal||c==&status;
        c->setVisible(basic||detailsVisible);
    }
    if(!detailsVisible){
        sidebar.setViewPosition(0,0);
        status.setBounds(sx,y,290,370);controls.setSize(290,y+374);return;
    }
    fxTitle.setBounds(sx,y,290,26);y+=28;
    fxEnable.setBounds(sx,y,290,30);y+=34;returnsLabel.setBounds(sx,y,290,24);y+=26;
    v3Label.setBounds(sx,y,130,26);v3Color.setBounds(sx+130,y,160,26);y+=30;
    rideLabel.setBounds(sx,y,130,26);ride.setBounds(sx+130,y,160,26);y+=32;
    eqReady.setBounds(sx,y,290,25);y+=29;
    loadRack.setBounds(sx,y,290,30);y+=32;
    rackResult.setBounds(sx,y,290,62);y+=66;
    modernRoom.setBounds(sx,y,290,25);y+=30;
    for(auto pair:std::initializer_list<std::pair<juce::Label*,juce::Slider*>>{
        {&bodyLabel,&body},{&airLabel,&air},{&unmudLabel,&unmud},{&nasalLabel,&nasal},{&edgeLabel,&edge},{&compLabel,&comp},{&essLabel,&ess},{&lofiLabel,&lofi},
        {&shortRoomLabel,&shortRoom},{&reverbLabel,&reverb},{&tailLabel,&tail},{&glueLabel,&glue},{&spreadLabel,&spread},{&distanceLabel,&distance},{&delayLabel,&delay},
        {&colorLabel,&color},{&smoothLabel,&smooth},{&noiseLabel,&noise}}){
        pair.first->setBounds(sx,y,130,26);pair.second->setBounds(sx+130,y,160,26);y+=30;
    }
    compReading.setBounds(sx,y,290,23);y+=24;
    softReverb.setBounds(sx,y,90,30);clearReverb.setBounds(sx+98,y,86,30);fx.setBounds(sx+192,y,98,30);y+=38;
    input.setBounds(sx,y,290,28);y+=34;fastMonitor.setBounds(sx,y,290,29);y+=34;refreshLatency.setBounds(sx,y,290,30);y+=36;offset.setBounds(sx,y,290,48);y+=58;down.setBounds(sx,y,140,52);up.setBounds(sx+150,y,140,52);y+=62;reset.setBounds(sx+50,y,190,30);y+=40;key.setBounds(sx,y,290,28);y+=32;antaresState.setBounds(sx,y,290,28);y+=32;autoKey.setBounds(sx,y,290,26);y+=29;followSections.setBounds(sx,y,290,26);y+=31;keySelect.setBounds(sx,y,140,28);scaleSelect.setBounds(sx+150,y,140,28);y+=37;
    micLabel.setBounds(sx,y,105,27);micGain.setBounds(sx+105,y,185,27);y+=32;
    fixTune.setBounds(sx,y,190,36);redetectTone.setBounds(sx+198,y,92,36);y+=44;polish.setBounds(sx,y,290,32);y+=40;autoEq.setBounds(sx,y,290,32);y+=40;loadPlugin.setBounds(sx,y,165,30);antares.setBounds(sx+173,y,117,30);y+=39;status.setBounds(sx,y,290,430);controls.setSize(290,y+434);}
void KaraokePage::paint(juce::Graphics& g){g.fillAll(juce::Colour(0xff10151e));g.setColour(juce::Colour(0xff222c3a));g.drawVerticalLine(getWidth()-322,64,static_cast<float>(getHeight()-20));}
