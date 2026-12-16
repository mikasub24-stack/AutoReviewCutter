import * as THREE from 'three';

const paints={
  broken:{top:'#739dc7',cloud:'#e7ebea',shade:'#a3b1ba',air:'#b9cace',cut:.47},
  overcast:{top:'#8998a7',cloud:'#d5dedf',shade:'#89959d',air:'#b8c3c4',cut:.64},
  dawn:{top:'#8396b3',cloud:'#f4e0c9',shade:'#aca8b5',air:'#d9bfaa',cut:.46},
};

// Native world-space sky. Camera translation is intentionally removed:
// a pan reveals a different part of the same sky, but walking doesn't drag it.
export function nativeWeather({mode='broken',coverage,seed=0},light){
  const settings=paints[mode], geometry=new THREE.SphereGeometry(1,40,24);
  const key=new THREE.Vector3(...light.sun).normalize();
  const horizon=new THREE.Color(light.sky);
  const material=new THREE.ShaderMaterial({
    name:'Live3D atmospheric clouds',
    uniforms:{
      horizon:{value:horizon}, zenith:{value:new THREE.Color(settings.top)},
      highCloud:{value:new THREE.Color(settings.cloud)}, underCloud:{value:new THREE.Color(settings.shade)},
      aerial:{value:new THREE.Color(settings.air)}, seed:{value:((seed%997)+1)*.097},
      coverage:{value:coverage??settings.cut}, sunDirection:{value:key}
    },
    vertexShader:`
      varying vec3 skyDirection;
      void main(){
        skyDirection=position;
        vec4 p=projectionMatrix*vec4(mat3(viewMatrix)*position,1.0);
        gl_Position=p.xyww;
      }`,
    fragmentShader:`
      varying vec3 skyDirection;
      uniform vec3 horizon,zenith,highCloud,underCloud,aerial,sunDirection;
      uniform float seed,coverage;
      float hash2(vec2 p){
        vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
        q+=dot(q,q.yzx+33.33);
        return fract((q.x+q.y)*q.z);
      }
      float noise2(vec2 p){
        vec2 i=floor(p),f=fract(p),u=f*f*(3.0-2.0*f);
        return mix(mix(hash2(i),hash2(i+vec2(1.,0.)),u.x),
                   mix(hash2(i+vec2(0.,1.)),hash2(i+vec2(1.,1.)),u.x),u.y);
      }
      float fbm(vec2 uv){
        const mat2 rotate=mat2(.82,.57,-.57,.82);
        float w=.50, n=0.;
        for(int i=0;i<5;i++){
          n+=w*noise2(uv);
          uv=rotate*uv*2.02+vec2(1.3,2.4);
          w*=.49;
        }
        return n;
      }
      float clouds(vec2 p){
        vec2 wobble=vec2(fbm(p*.72+7.),fbm(p*.69-8.));
        return fbm(p+1.15*(wobble-.50));
      }
      void main(){
        vec3 dir=normalize(skyDirection);
        float y=max(0.,dir.y);
        float f=smoothstep(-.02,.31,dir.y);
        float sun=max(0.,dot(dir,sunDirection));
        vec3 air=mix(horizon,aerial,smoothstep(.0,.17,y)*.45);
        vec3 sky=mix(air,zenith,pow(f,.93))+
          vec3(.062,.042,.022)*pow(sun,5.)*f;
        // Two separate fields: broad low clouds and a thinner, finer layer.
        // Planar mapping flattens cloud silhouettes toward the horizon.
        vec2 plane=dir.xz/(.25+y*1.23);
        vec2 p=plane*vec2(2.2,2.7)+vec2(.7*seed,1.27*seed);
        vec2 pHigh=mat2(.79,.61,-.61,.79)*plane*vec2(2.9,4.2)+vec2(-1.1*seed,32.);
        float farNoise=clouds(pHigh*.94);
        float slips=smoothstep(.53,.76,farNoise)*(.17+.17*coverage);
        sky=mix(sky,highCloud,slips*smoothstep(.025,.32,y));
        float peaks=clouds(p);
        float threshold=.61-coverage*.30;
        float cloud=smoothstep(threshold-.068,threshold+.115,peaks);
        float lit=clouds(p+.13*sunDirection.xz);
        float body=smoothstep(threshold-.04,threshold+.29,peaks);
        float shape=clamp(.58+(lit-peaks)*2.3-body*.46,0.,1.);
        vec3 top=mix(underCloud,highCloud,.27+.73*shape);
        top+=vec3(.045,.037,.021)*pow(sun,7.)*(1.0-body);
        sky=mix(sky,top,cloud*smoothstep(.018,.21,y)*.99);
        // Fog and cloud color meet seamlessly at the distant treeline.
        sky=mix(horizon,sky,smoothstep(-.028,.105,dir.y));
        gl_FragColor=vec4(sky,1.0);
        #include <colorspace_fragment>
      }`,
    side:THREE.BackSide,depthTest:false,depthWrite:false,toneMapped:false
  });
  const mesh=new THREE.Mesh(geometry,material);mesh.name='Live3D weather dome';
  mesh.frustumCulled=false;mesh.renderOrder=-10000;
  return mesh;
}
