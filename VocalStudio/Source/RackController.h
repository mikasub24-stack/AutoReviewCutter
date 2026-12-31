#pragma once
#include "Engine.h"
#include "PluginCatalog.h"
#include <deque>
#include <map>
#include <set>

// Everything the Bàn làm việc window does to the running project: add, remove, switch off and reorder inserts, open their windows,
// and keep the user's rack between runs. The project host (a separate process) owns the plug-ins and answers one command at a time;
// this class queues the commands, and replays the saved rack on top of the project when it has loaded.
class RackController final:private juce::Timer {
public:
    explicit RackController(StudioEngine&);
    ~RackController() override;
    PluginCatalog catalog;
    static constexpr int busTotal=6;
    static juce::String busName(int bus);          // MIC, NHẠC, VERB, PLATE, ECHO, MASTER
    std::vector<ProjectHost::InsertRow> rows() const;
    bool active() const{return engine.project()!=nullptr;}
    bool working() const{return inFlight||!queue.empty()||applying||saving;}
    juce::String message() const{return text;}
    void say(const juce::String& line){text=line;if(changed)changed();}
    void add(int bus,const juce::PluginDescription&);
    void remove(int id);
    void bypass(int id,bool on);
    void bypassBus(int bus,bool on);
    void move(int id,int position);
    void open(int id);
    void save();                                    // writes the user's rack now
    void forget();                                  // deletes the saved rack: the next load is the project as it came
    bool hasSaved() const;
    std::function<void()> changed;
private:
    struct Op {int kind=0,a=0,b=0;juce::String xml,key;};
    struct Saved {juce::String key;int id=-1,bus=0,pos=0;bool added=false,removed=false,bypass=false;juce::MemoryBlock blob;};
    void timerCallback() override;
    void beginProject(ProjectHost&);
    void finish(ProjectHost&);
    void applyStep(ProjectHost&);
    void saveStep(ProjectHost&);
    void writeFile(ProjectHost&);
    juce::File fileFor(ProjectHost&) const;
    void touch();
    StudioEngine& engine;
    unsigned lastHost=0;
    std::deque<Op> queue;
    Op current;
    bool inFlight=false;
    // Saved rack being replayed
    std::vector<Saved> plan;
    std::map<juce::String,int> idOf;
    bool applying=false;
    int applyPhase=0;
    double applyStarted=0;
    std::deque<std::pair<int,juce::MemoryBlock>> states;   // saved settings still to hand to the project host, one at a time
    // Saving
    std::set<int> stateful;                         // plug-ins whose own state is kept (the ones the user added or edited)
    std::map<int,juce::MemoryBlock> blobs;
    std::deque<int> exportIds;
    int exporting=-1;
    double exportStarted=0;
    bool saving=false,dirty=false;
    double dirtyAt=0;
    juce::String text;
};
