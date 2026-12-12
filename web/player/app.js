(function(){
"use strict";
function loadPart(i){
  return fetch("/player/app_p"+i+".b64?v=46").then(function(r){
    if(!r.ok) throw new Error("missing app_p"+i+".b64");
    return r.text();
  });
}
var idxs=[]; for(var i=0;i<8;i++) idxs.push(i);
Promise.all(idxs.map(loadPart)).then(function(parts){
  var code = atob(parts.join("").replace(/\s+/g,""));
  var s = document.createElement("script");
  s.text = code;
  document.head.appendChild(s);
}).catch(function(e){
  console.error("Failed to assemble player app", e);
});
})();
