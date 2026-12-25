import { useEffect, useState } from "react";
import { terminalTabFromHash, type TerminalTab } from "./productRoutes";
import WorkspaceNavigation from "./WorkspaceNavigation";
/** The search every page shares. It lives with the other pages' tools, outside this bundle, and loads when it is asked
 *  for. When it can't be loaded, the desk's own command line opens instead. */
const FIND={module:"/research-ui/explore/find.js",styles:"/research-ui/explore/explore.css"};
async function openFind(){
  try{
    if(!document.querySelector(`link[href="${FIND.styles}"]`)){
      const sheet=document.createElement("link");
      sheet.rel="stylesheet";sheet.href=FIND.styles;
      const ready=new Promise(done=>{sheet.onload=sheet.onerror=done;});
      document.head.append(sheet);
      await ready;
    }
    document.documentElement.dataset.explore="";
    (await import(/* @vite-ignore */ FIND.module)).openFind();
  }catch{document.dispatchEvent(new Event("seiche:open-commands"));}
}
export default function ResearchHeader() {
  // No desk view in the address is the front page: the Overview tab.
  const [tab,setTab]=useState<TerminalTab|null>(()=>terminalTabFromHash(location.hash));
  const [institution,setInstitution]=useState<string|null>(()=>{const values=new URLSearchParams(location.search).getAll("institution");return values.length===1&&values[0].length<=96&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(values[0])?values[0]:null;});
  const contextLink=(href:string)=>{if(!institution)return href;const url=new URL(href,location.href);url.searchParams.set("institution",institution);return url.href;};
  // Overview returns to the bare front page in place: the address loses its view, and the entry
  // and the desk follow the same hashchange a tab link sends.
  const goOverview=()=>{history.pushState(null,"",location.pathname+location.search);window.dispatchEvent(new HashChangeEvent("hashchange"));window.scrollTo(0,0);};
  const clearContext=()=>{const url=new URL(location.href);url.searchParams.delete("institution");history.replaceState(null,"",url);setInstitution(null);};
  useEffect(()=>{const navigate=()=>{const next=terminalTabFromHash(location.hash);if(next||!location.hash)setTab(next);};window.addEventListener("hashchange",navigate);return()=>window.removeEventListener("hashchange",navigate);},[]);
  useEffect(()=>{document.addEventListener("seiche:open-find",openFind);return()=>document.removeEventListener("seiche:open-find",openFind);},[]);
  return <><a className="research-skip" href="#main" onClick={event=>{event.preventDefault();const main=document.getElementById("main");main?.setAttribute("tabindex","-1");main?.focus();main?.scrollIntoView();}}>Skip to content</a><header className="research-header"><div className="research-mast">
    <a className="research-identity" href={contextLink("/")}><svg viewBox="0 0 36 36" aria-hidden="true"><circle cx="18" cy="18" r="14"/><path d="M7 17c5-8 9 8 14 0s7-5 8-2M7 23c5-8 9 8 14 0s7-5 8-2"/></svg><span><strong>Seiche</strong></span></a>
    <nav className="research-network" aria-label="Products"><a href={contextLink("https://liquilens.in/")}>LiquiLens</a><a href={contextLink("/")} aria-current="page">Seiche</a><a href={contextLink("https://liquilens-undertow.com/")}>Undertow</a></nav><button type="button" className="research-search" onClick={openFind}>Find<kbd aria-hidden="true">/</kbd></button><a className="research-api" href="/developers">API &amp; MCP</a></div>
    <WorkspaceNavigation tab={tab} goTab={target=>{location.hash=encodeURIComponent(target.toLowerCase());}} goOverview={goOverview}
      contextLink={contextLink} openCommands={()=>document.dispatchEvent(new Event("seiche:open-commands"))}
      openHelp={()=>document.dispatchEvent(new Event("seiche:open-help"))}/>
    {institution&&<div className="research-context"><span>Institution review</span><a href={contextLink("https://liquilens.in/")}>Return to institution evidence →</a><button type="button" aria-label="Clear institution review context" onClick={clearContext}>Clear</button></div>}
  </header></>;
}
