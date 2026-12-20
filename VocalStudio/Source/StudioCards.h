#pragma once
// Raised "card" controls for the status area: a notice card with an accent strip and a scrolling list of plug-in slot cards.
#include <juce_gui_basics/juce_gui_basics.h>
#include <cmath>
#include <vector>

namespace studiocards {
inline juce::String t(const char* utf8){return juce::String::fromUTF8(utf8);}
inline const juce::Colour cardTop{0xff2a3a4e},cardBottom{0xff202c3c},cardEdge{0xff3d4f66},textLight{0xffe9eef6},textMuted{0xffa9b7ca};
inline const juce::Colour okColour{0xff56d9bd},warnColour{0xffffb454},busyColour{0xff62b6ff},waitColour{0xff7f93ad};

inline void raisedCard(juce::Graphics& g,juce::Rectangle<float> r,float radius){
    juce::DropShadow(juce::Colours::black.withAlpha(.5f),6,{0,2}).drawForRectangle(g,r.toNearestInt());
    g.setGradientFill(juce::ColourGradient(cardTop,0.f,r.getY(),cardBottom,0.f,r.getBottom(),false));
    g.fillRoundedRectangle(r,radius);
    g.setColour(cardEdge);
    g.drawRoundedRectangle(r.reduced(.5f),radius,1.f);
}
}

// One-line status with a coloured strip on the left (teal = ready, blue = loading, amber = needs attention).
class NoticeCard final : public juce::Label {
public:
    juce::Colour accent{studiocards::okColour};
    void paint(juce::Graphics& g) override {
        auto area=getLocalBounds().toFloat().reduced(4.f,3.f);
        studiocards::raisedCard(g,area,9.f);
        g.setColour(accent);
        g.fillRoundedRectangle(area.getX()+8.f,area.getY()+9.f,4.f,juce::jmax(6.f,area.getHeight()-18.f),2.f);
        g.setColour(studiocards::textLight);
        g.setFont(getFont());
        g.drawFittedText(getText(),getLocalBounds().withTrimmedLeft(26).withTrimmedRight(12).reduced(0,3),juce::Justification::centredLeft,2);
    }
};

// The plug-in report as a list of raised cards, one per slot, with a status pill (loaded / failed / waiting).
class SlotCards final : public juce::Component {
public:
    void setReport(const juce::String& report,const juce::String& title){
        rows.clear();before.clear();after.clear();
        for(auto line:juce::StringArray::fromLines(report)){
            line=line.trim();
            if(line.isEmpty()||line==title.trim())continue;
            Row row;
            if(parseRow(line,row)){rows.push_back(row);continue;}
            (rows.empty()?before:after).add(line);
        }
        repaint();
    }
    int heightFor(int width) const {
        return textHeight(before,width,12.f)+int(rows.size())*(rowHeight+gap)+textHeight(after,width,11.f)+8;
    }
private:
    enum class State{ok,bad,waiting};
    struct Row{int number=0;juce::String bus,name,status;State state=State::waiting;};
    std::vector<Row> rows;
    juce::StringArray before,after;
    static constexpr int rowHeight=28,gap=5;

    static bool parseRow(const juce::String& line,Row& row){
        const int dot=line.indexOfChar('.');
        if(dot<=0||dot>2||!line.substring(0,dot).containsOnly("0123456789"))return false;
        auto rest=line.substring(dot+1).trim();
        const int lastGap=rest.lastIndexOf("  ");
        if(lastGap<=0)return false;
        row.number=line.substring(0,dot).getIntValue();
        row.status=rest.substring(lastGap).trim();
        rest=rest.substring(0,lastGap).trim();
        const int firstGap=rest.indexOf("  ");
        row.bus=firstGap>0?rest.substring(0,firstGap).trim():juce::String();
        row.name=firstGap>0?rest.substring(firstGap).trim():rest;
        row.state=row.status==studiocards::t("Đã nạp")?State::ok:row.status==studiocards::t("Lỗi")?State::bad:State::waiting;
        return true;
    }
    static juce::AttributedString textOf(const juce::StringArray& lines,float size){
        juce::AttributedString text;
        text.setJustification(juce::Justification::topLeft);
        for(const auto& n:lines)
            text.append(n+"\n",juce::Font(juce::FontOptions(size)),n.contains(" · ")?studiocards::warnColour:studiocards::textMuted);
        return text;
    }
    static int textHeight(const juce::StringArray& lines,int width,float size){
        if(lines.isEmpty())return 0;
        juce::TextLayout layout;
        layout.createLayout(textOf(lines,size),float(juce::jmax(40,width-20)));
        return int(std::ceil(layout.getHeight()))+12;
    }
    static void drawText(juce::Graphics& g,const juce::StringArray& lines,int width,int y,float size){
        if(lines.isEmpty())return;
        juce::TextLayout layout;
        layout.createLayout(textOf(lines,size),float(juce::jmax(40,width-20)));
        layout.draw(g,juce::Rectangle<float>(10.f,float(y+4),float(width-20),layout.getHeight()+2.f));
    }
    void paint(juce::Graphics& g) override {
        const int w=getWidth();
        int y=4;
        drawText(g,before,w,y,12.f);
        y+=textHeight(before,w,12.f);
        for(const auto& row:rows){
            const auto r=juce::Rectangle<float>(5.f,float(y),float(w-10),float(rowHeight));
            studiocards::raisedCard(g,r,7.f);
            const auto mark=row.state==State::ok?studiocards::okColour:row.state==State::bad?studiocards::warnColour:studiocards::waitColour;
            g.setColour(mark);
            g.fillEllipse(r.getX()+10.f,r.getCentreY()-4.f,8.f,8.f);
            g.setFont(juce::Font(juce::FontOptions(11.f)));
            g.setColour(studiocards::textMuted);
            g.drawText(juce::String(row.number),juce::Rectangle<float>(r.getX()+22.f,r.getY(),18.f,r.getHeight()),juce::Justification::centredLeft);
            g.drawText(row.bus,juce::Rectangle<float>(r.getX()+42.f,r.getY(),70.f,r.getHeight()),juce::Justification::centredLeft,true);
            const auto pill=juce::Rectangle<float>(r.getRight()-70.f,r.getCentreY()-9.f,62.f,18.f);
            g.setColour(mark.withAlpha(.20f));
            g.fillRoundedRectangle(pill,9.f);
            g.setColour(mark);
            g.drawText(row.status,pill,juce::Justification::centred);
            g.setColour(studiocards::textLight);
            g.setFont(juce::Font(juce::FontOptions(12.f)));
            g.drawText(row.name,juce::Rectangle<float>(r.getX()+114.f,r.getY(),pill.getX()-r.getX()-120.f,r.getHeight()),juce::Justification::centredLeft,true);
            y+=rowHeight+gap;
        }
        drawText(g,after,w,y,11.f);
    }
};
