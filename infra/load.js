import http from "k6/http";
import { check, sleep } from "k6";

export const options = {vus:5,duration:"20s",thresholds:{http_req_failed:["rate==0"],http_req_duration:["p(95)<1000"]}};
const base = __ENV.PLANT_URL || "http://localhost:8080";
export function setup(){
  const r=http.post(base+"/api/auth/demo","{}",{headers:{"Content-Type":"application/json"}});
  if(r.status!==200)throw new Error("Demo session failed");
  return r.cookies.plant_session[0].value;
}
export default function(token){
  const r=http.get(base+"/api/workspace",{cookies:{plant_session:token}});
  check(r,{"workspace accessible":response=>response.status===200 && response.json("tasks").length===8});
  sleep(0.3);
}
