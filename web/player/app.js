(function(){
"use strict";
function loadPart(i){
  return fetch("/player/app_p"+i+".b64?v=44").then(function(r){return r.text();});
}
Promise.all([0,1,2,3].map(loadPart)).then(function(parts){
  var code = atob(parts.join(""));
  var s = document.createElement("script");
  s.text = code;
  document.head.appendChild(s);
}).catch(function(e){
  console.error("Failed to assemble player app", e);
});
})();
