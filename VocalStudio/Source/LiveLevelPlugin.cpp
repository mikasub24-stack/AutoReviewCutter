#include <juce_audio_processors/juce_audio_processors.h>
#include "LiveLevel.h"

class LiveLevelPlugin final : public juce::AudioProcessor {
    vocal::LiveLevel dsp;
public:
    LiveLevelPlugin():juce::AudioProcessor(BusesProperties()
        .withInput("Mic",juce::AudioChannelSet::stereo(),true)
        .withOutput("Monitor",juce::AudioChannelSet::stereo(),true)){}
    const juce::String getName() const override { return "VocalStudio Live Level"; }
    void prepareToPlay(double sr,int) override {dsp.prepare(sr);}
    void releaseResources() override {}
    void reset() override {dsp.reset();}
    bool isBusesLayoutSupported(const BusesLayout& layout) const override {
        return layout.getMainInputChannelSet()==juce::AudioChannelSet::stereo()
            && layout.getMainOutputChannelSet()==juce::AudioChannelSet::stereo();
    }
    void processBlock(juce::AudioBuffer<float>& buffer,juce::MidiBuffer&) override {
        juce::ScopedNoDenormals noDenormals;
        if(buffer.getNumChannels()!=2)return;
        auto* l=buffer.getWritePointer(0);auto* r=buffer.getWritePointer(1);
        for(int i=0;i<buffer.getNumSamples();++i)dsp.process(l[i],r[i]);
    }
    double getTailLengthSeconds() const override{return 0;}
    bool acceptsMidi() const override{return false;}
    bool producesMidi() const override{return false;}
    juce::AudioProcessorEditor* createEditor() override{return nullptr;}
    bool hasEditor() const override{return false;}
    int getNumPrograms() override{return 1;}
    int getCurrentProgram() override{return 0;}
    void setCurrentProgram(int) override{}
    const juce::String getProgramName(int) override{return {};}
    void changeProgramName(int,const juce::String&) override{}
    void getStateInformation(juce::MemoryBlock& b) override {b.reset();}
    void setStateInformation(const void*,int) override {}
};
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter(){return new LiveLevelPlugin();}
