#pragma once
#include "RackController.h"
#include <array>

// "Bàn làm việc": the rack of the running project laid out like a DAW. Tracks on the left, the inserts of the chosen track in the
// middle (switch on/off, open, reorder by dragging, remove, add from the scanned list), and a mixer along the bottom.
class RackView final:public juce::Component,private juce::Timer {
public:
    RackView(RackController&,StudioEngine&);
    ~RackView() override;
    void paint(juce::Graphics&) override;
    void resized() override;
    void mouseDown(const juce::MouseEvent&) override;
    void mouseDrag(const juce::MouseEvent&) override;
    void mouseUp(const juce::MouseEvent&) override;
    void mouseDoubleClick(const juce::MouseEvent&) override;
    // Wired by the page that owns the real vocal and music sliders, so a change here is saved with the others.
    std::function<void(double)> setVocalDb,setBeat;
private:
    enum Hit {none,power,openIt,up,down,remove,row};
    struct Target {Hit hit=none;int id=-1,index=-1;};
    void timerCallback() override;
    Target targetAt(juce::Point<int>) const;
    int busAt(juce::Point<int>) const;
    int stripAt(juce::Point<int>) const;
    std::vector<ProjectHost::InsertRow> inBus(int bus) const;
    void showAddMenu();
    juce::Rectangle<int> rowRect(int index) const;
    static juce::Colour colourOf(int bus);
    RackController& controller;
    StudioEngine& engine;
    juce::TextButton scanButton,saveButton,forgetButton,addButton;
    juce::Slider vocalFader,beatFader;
    std::vector<ProjectHost::InsertRow> cache;
    unsigned seen=0xffffffffu;
    int selected=0;
    std::array<float,RackController::busTotal> level{};
    juce::Rectangle<int> header,tracks,inspector,mixer,hint;
    // dragging an insert to a new place
    int dragId=-1,dragFrom=-1,dropAt=-1;
    juce::Point<int> pressed;
    bool dragging=false;
    std::vector<juce::PluginDescription> menuItems;
};
class RackWindow final:public juce::DocumentWindow {
public:
    RackWindow(RackController&,StudioEngine&,std::function<void(RackView&)> wire);
    void closeButtonPressed() override{setVisible(false);}
    RackView* view() const{return content;}
private:
    RackView* content=nullptr;
};
