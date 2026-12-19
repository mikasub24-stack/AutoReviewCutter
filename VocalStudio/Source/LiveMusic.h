#pragma once
#include "Pitch.h"
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
namespace vocal {
struct LiveKey {int tonic=-1;bool minor=false;double confidence=0;std::uint64_t generation=0,revision=0;SectionKey section{};};
// Never count UI polls as independent evidence. An accepted modulation
// requires a progression, multiple fresh windows and a better fitting scale.
class LiveToneLock {
public:
    bool select(const std::string& id,std::uint64_t generation){
        if(id==identity)return false;
        identity=id;clear(generation);return true;
    }
    void clear(std::uint64_t generation) noexcept {held={}; earliest=generation;lastRevision=0;resetVotes();}
    void observe(const LiveKey& found,bool advertisement,bool follow=false) noexcept {
        if(advertisement||found.generation<earliest){resetVotes();return;}
        if(held.tonic<0){
            if(found.tonic>=0&&found.tonic<12&&found.confidence>=.55)held=found;
            lastRevision=found.revision;return;
        }
        if(!follow){resetVotes();lastRevision=found.revision;return;}
        if(found.revision==lastRevision)return;
        if(found.generation!=epoch||found.revision!=lastRevision+1)resetVotes();
        epoch=found.generation;lastRevision=found.revision;
        const auto& s=found.section;
        if(s.tonic<0||s.tonic>=12||!(s.confidence>=.48)){resetVotes();return;}
        const auto asMajor=[](int tonic,bool minor){return (tonic+(minor?3:0))%12;};
        // E.g. D major and B minor have the same set of allowed notes.
        // Preserve the held mode for a lift instead of toggling relatives.
        const int family=asMajor(s.tonic,s.minor);
        if(family==asMajor(held.tonic,held.minor)){resetVotes();return;}
        const auto fit=[](const std::array<double,12>& bins,int key,bool minor){
            const int major=minor?(key+3)%12:key;
            double coverage=0;
            for(int d:{0,2,4,5,7,9,11})coverage+=bins[(major+d)%12];
            return coverage;
        };
        int distinct=0;
        for(double v:s.notes)if(v>.052)++distinct;
        const double delta=fit(s.notes,s.tonic,s.minor)-fit(s.notes,held.tonic,held.minor);
        const double recentFit=fit(s.recent,s.tonic,s.minor);
        const double now=recentFit-fit(s.recent,held.tonic,held.minor);
        // Require evidence outside the old scale. A strong new section can
        // begin while much of the longer window still belongs to the old key.
        const bool recentShift=recentFit>.69&&now>.21;
        const bool outside=delta>.075||(delta>.045&&now>.125&&recentFit>.70);
        if(distinct<5||now<-.02||(!outside&&!recentShift)){resetVotes();return;}
        if(candidate!=family){resetVotes();candidate=family;}
        ++votes;
        if(s.minor!=held.minor)++otherMode;
        if(s.confidence>=.62)++strongVotes;
        if(recentShift)++strongRecent;else strongRecent=0;
        if(strongRecent>=2 || (votes>=2&&delta>.145&&now>.10))pending=true;
        if(votes>5)pending=false; // ambiguous windows must not latch the hold
        if(votes>=(delta>.17?3:4)&&strongVotes>=2&&outside&&delta>.085){
            const bool minor=otherMode==votes&&strongVotes>=3?s.minor:held.minor;
            held={(family+(minor?9:0))%12,minor,s.confidence,found.generation,found.revision};
            resetVotes();
        }
    }
    bool waiting() const noexcept {return pending;}
    LiveKey get() const noexcept {return held;}
private:
    std::string identity;
    std::uint64_t earliest=0;
    LiveKey held{};
    std::uint64_t epoch=0,lastRevision=0;
    int candidate=-1,votes=0,strongVotes=0,strongRecent=0,otherMode=0;
    bool pending=false;
    void resetVotes() noexcept {candidate=-1;votes=strongRecent=strongVotes=otherMode=0;pending=false;}
};
struct LiveStatistics {std::uint64_t inputFrames=0,outputFrames=0,droppedFrames=0,underflows=0;std::size_t queuedFrames=0;};
// The browser's audio is intercepted before device playback. This stream never
// contains microphone or our own rendered output, so it cannot form loopback.
class LiveMusic {
public:
    LiveMusic();~LiveMusic();
    LiveMusic(const LiveMusic&)=delete;LiveMusic& operator=(const LiveMusic&)=delete;
    void start();void stop();
    std::size_t push(const float* const* channels,int numChannels,int frames) noexcept;
    void render(float* left,float* right,int frames,double outputRate,bool projectGain=false) noexcept;
    void beginSong();
    void setSemitones(int) noexcept;
    int semitones() const noexcept;
    LiveKey key() const;
    LiveStatistics statistics() const noexcept;
    double processingLatencyMs() const noexcept;
    std::atomic<float> gain{.7f};
private:
    struct Impl;std::unique_ptr<Impl> impl;
};
}
