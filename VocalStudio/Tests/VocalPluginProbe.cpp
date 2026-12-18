#include "VendorVocalRack.h"
#include <juce_gui_basics/juce_gui_basics.h>
#include <iostream>

int main(){
    juce::ScopedJuceInitialiser_GUI gui;
    juce::AudioPluginFormatManager formats;formats.addDefaultFormats();
    vocal::VendorVocalRack rack;rack.prepare(48000,256);
    const auto status=rack.loadKnown(formats);
    auto* report=new juce::DynamicObject();
    report->setProperty("result",status);
    report->setProperty("colorEqVerified",rack.active(vocal::VendorVocalRack::ColorEq));
    report->setProperty("compressorVerified",rack.active(vocal::VendorVocalRack::Compressor));
    report->setProperty("deEsserVerified",rack.active(vocal::VendorVocalRack::DeEsser));
    std::cout<<juce::JSON::toString(juce::var(report)).toStdString()<<std::endl;
    return rack.active(vocal::VendorVocalRack::ColorEq)?0:3;
}
