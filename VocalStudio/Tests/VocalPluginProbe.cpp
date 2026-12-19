#include "VendorVocalRack.h"
#include <juce_gui_basics/juce_gui_basics.h>
#include <iostream>

int main(int argc,char** argv){
    const bool liveCut=argc==2&&juce::String(argv[1])=="--live-cut";
    juce::ScopedJuceInitialiser_GUI gui;
    juce::AudioPluginFormatManager formats;formats.addDefaultFormats();
    vocal::VendorVocalRack rack;rack.prepare(48000,256);
    const auto status=rack.loadKnown(formats,liveCut);
    auto* report=new juce::DynamicObject();
    report->setProperty("result",status);
    report->setProperty("liveCut",liveCut);
    report->setProperty("colorFileFound",rack.moduleFound(vocal::VendorVocalRack::ColorEq));
    report->setProperty("compressorFileFound",rack.moduleFound(vocal::VendorVocalRack::Compressor));
    report->setProperty("deEsserFileFound",rack.moduleFound(vocal::VendorVocalRack::DeEsser));
    report->setProperty("shortRoomVerified",rack.active(vocal::VendorVocalRack::ShortRoom));
    report->setProperty("longRoomVerified",rack.active(vocal::VendorVocalRack::LongRoom));
    report->setProperty("saturnVerified",rack.active(vocal::VendorVocalRack::Saturation));
    report->setProperty("echoVerified",rack.active(vocal::VendorVocalRack::Echo));
    report->setProperty("colorEqVerified",rack.active(vocal::VendorVocalRack::ColorEq));
    report->setProperty("compressorVerified",rack.active(vocal::VendorVocalRack::Compressor));
    report->setProperty("deEsserVerified",rack.active(vocal::VendorVocalRack::DeEsser));
    std::cout<<juce::JSON::toString(juce::var(report)).toStdString()<<std::endl;
    return rack.active(vocal::VendorVocalRack::ColorEq)?0:3;
}
