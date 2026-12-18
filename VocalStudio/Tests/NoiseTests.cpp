#include "Dsp.h"
#include <cmath>
#include <iostream>
#include <stdexcept>
void check(bool ok,const char* note){if(!ok)throw std::runtime_error(note);}
int main(){try {
 for(double sr:{44100.,48000.,96000.}){
  vocal::NoiseExpander noise;noise.prepare(sr);
  float l=.001f,r=-l;noise.process(l,r,0);check(l==.001f&&r==-.001f,"disabled is exact");
  for(int i=0;i<sr;++i){l=.001f;r=-l;noise.process(l,r,1);}
  check(l>.00023f&&l<.00028f&&std::abs(l+r)<.00001f,"bounded noise reduction and linked channels");
  for(int i=0;i<sr*.018;++i){l=.08f;r=-l;noise.process(l,r,1);}
  check(l>.079f,"opens quickly when singing");
  for(int i=0;i<sr*.018;++i){l=.001f;r=-l;noise.process(l,r,1);}
  check(l>.00095f,"short syllable gap does not chop immediately");
  for(int i=0;i<sr;++i){l=.001f;r=-l;noise.process(l,r,0);}
  check(l>.000995f,"turning off returns to unity");
 }
 std::cout<<"PASS: exact bypass, soft noise reduction, preserves attack/gaps at three sample rates\n";
 return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}}
