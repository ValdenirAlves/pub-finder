const requests = [], markers = [], watches = new Map(), timers = new Map();
const browserFetch = window.fetch.bind(window);
const installMedia = new EventTarget();
installMedia.matches = false;
let connected = true;
Object.defineProperty(navigator, "onLine", { get: () => connected });
const browserMatchMedia = window.matchMedia.bind(window);
window.matchMedia = (query) => query === "(display-mode: standalone)" ? installMedia : browserMatchMedia(query);
window.addEventListener("beforeinstallprompt", (event) => {
    if (event.isTrusted) {
        event.preventDefault();
        event.stopImmediatePropagation();
    }
}, { capture: true });

const seedCaches = Promise.all([caches.open("pubfinder-obsolete"), caches.open("other-app-test")]);
const registerWorker = navigator.serviceWorker.register.bind(navigator.serviceWorker);
navigator.serviceWorker.register = async (...args) => {
    await seedCaches;
    return registerWorker(...args);
};

let geo, geoFail, ready, view, circle, info, clock = 0, hidden = false, id = 100000;
const realTimeout = window.setTimeout, realClear = window.clearTimeout;
Object.defineProperty(performance, "now", {value:()=>clock});
Object.defineProperty(document, "hidden", {get:()=>hidden});
window.setTimeout = (fn, delay) => {
    if (delay < 1000) return realTimeout(fn,delay);
    const timer = ++id;
    timers.set(timer, {fn, at:clock+delay});
    return timer;
};
window.clearTimeout = (timer) => {if (!timers.delete(timer)) realClear(timer);};
const tick = () => new Promise(resolve=>realTimeout(resolve,10));
async function advance(ms) {
    const target = clock + ms;
    while(true) {
        const first = [...timers.entries()].sort((a,b)=>a[1].at-b[1].at)[0];
        if (!first || first[1].at > target) break;
        timers.delete(first[0]); clock=first[1].at; first[1].fn(); await tick();
    }
    clock=target; await tick();
}
Object.defineProperty(navigator,"geolocation",{value:{
    getCurrentPosition(ok,fail){geo=ok;geoFail=fail;},
    watchPosition(ok,fail){watches.set(++id,{ok,fail});return id;},
    clearWatch(watch){watches.delete(watch);},
}});
const append=document.head.append.bind(document.head);
document.head.append=(node)=>{
    if (node.src?.startsWith("https://maps.googleapis.com/")) {ready=window.pubFinderMapsReady;return;}
    append(node);
};
window.google={maps:{importLibrary:async(name)=>({
    maps:{
        Map:class {
            constructor(element, options) {
                this.center = options.center;
                this.options = options;
                this.events = new Map();
                const stack = document.createElement("div");
                Object.assign(stack.style, {
                    position: "absolute", right: "0", bottom: "24px",
                    display: "flex", flexDirection: "column", alignItems: "flex-end",
                });
                this.zoom = document.createElement("div");
                Object.assign(this.zoom.style, {width: "44px", height: "64px", marginRight: "10px"});
                stack.append(this.zoom);

                this.attribution = document.createElement("div");
                Object.assign(this.attribution.style, {position: "absolute", right: "0", bottom: "0"});
                this.attribution.textContent = "Mock Google Maps attribution";
                element.style.position = "relative";
                element.append(stack, this.attribution);

                this.controls = {rightBottom: {push: (control) => stack.insertBefore(control, this.zoom)}};
                view = this;
            }
            getCenter(){return {lat:()=>this.center.lat,lng:()=>this.center.lng};}
            setCenter(value){this.center=value;}
            setZoom(){}
            fitBounds(){this.fit=(this.fit??0)+1;}
            addListener(name,fn){this.events.set(name,fn);}
            getMapCapabilities(){return {isAdvancedMarkersAvailable:true};}
        },
        Circle:class {setOptions(options){circle=options;}},
        InfoWindow:class {close(){} setContent(node){info=node;} open(){}},
    },
    marker:{AdvancedMarkerElement:class extends EventTarget {
        constructor(options){super();Object.assign(this,options);markers.push(this);}
        append(node){this.icon=node;}
    }},
    core:{
        ControlPosition: {INLINE_END_BLOCK_END: "rightBottom"},
        LatLngBounds: class {extend(){} getNorthEast(){return {equals:()=>false};} getSouthWest(){}},
    },
})[name]}};
window.fetch=(url,options)=>new Promise(resolve=>requests.push({query:new URL(url,location.href).searchParams,options,resolve}));
