/* TripSync modular single-page web client. All product writes go through the versioned BFF. */
const API = '/api/v1';
const ICONS = {
  compass:'<circle cx="12" cy="12" r="9"/><path d="m16.2 7.8-2.7 6.1-5.7 2.3 2.7-6.1z"/>',
  home:'<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-6v-7h-4v7H4a1 1 0 0 1-1-1z"/>',
  plane:'<path d="m22 2-7 20-4-9-9-4z"/><path d="M22 2 11 13"/>',
  users:'<path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="10" cy="7" r="4"/><path d="M20 8v6m3-3h-6"/>',
  map:'<path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3z"/><path d="M9 3v15m6-12v15"/>',
  bed:'<path d="M3 7v13M3 17h18v3M7 13h10a4 4 0 0 1 4 4H3v-1a3 3 0 0 1 4-3z"/><path d="M7 13V9a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v4"/>',
  spark:'<path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="m19 15 .9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9z"/>',
  wallet:'<rect x="3" y="5" width="18" height="15" rx="2"/><path d="M3 9h18m-5 5h2"/>',
  bell:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M10 21h4"/>',
  file:'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6m-12 5h8m-8 4h8"/>',
  settings:'<circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.6a8 8 0 0 1-1.7 1l-.3 1.8h-2.8l-.3-1.8a8 8 0 0 1-1.7-1l-1.7.6-1.4-2.4L5.3 15a8 8 0 0 1 0-2l-1.4-1.1 1.4-2.4 1.7.6a8 8 0 0 1 1.7-1L9 7.3h2.8l.3 1.8a8 8 0 0 1 1.7 1l1.7-.6 1.4 2.4-1.4 1.1a8 8 0 0 1-.1 2z"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  arrow:'<path d="M5 12h14m-7-7 7 7-7 7"/>',
  back:'<path d="m15 18-6-6 6-6"/>',
  search:'<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
  calendar:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
  pin:'<path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/>',
  check:'<path d="m5 12 4 4L19 6"/>',
  close:'<path d="m18 6-12 12M6 6l12 12"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  star:'<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9z"/>',
  heart:'<path d="M20.8 8.6c0 4.2-8.8 10-8.8 10S3.2 12.8 3.2 8.6A4.6 4.6 0 0 1 12 6.3a4.6 4.6 0 0 1 8.8 2.3Z"/>',
  edit:'<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z"/>',
  trash:'<path d="M3 6h18m-2 0-1 14H6L5 6m3 0V4h8v2m-6 4v6m4-6v6"/>',
  send:'<path d="m22 2-7 20-4-9-9-4z"/><path d="M22 2 11 13"/>',
  menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',
  sparkle:'<path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>',
  shield:'<path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z"/><path d="m9 12 2 2 4-4"/>',
  link:'<path d="M10 13a5 5 0 0 0 7.1 0l3-3A5 5 0 0 0 13 2.9l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.1 0l-3 3a5 5 0 0 0 7.1 7.1l1.7-1.7"/>',
  logout:'<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5m5 5H9"/>',
  upload:'<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5m5-5v12"/>',
  phone:'<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.4 19.4 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7l.5 2.7a2 2 0 0 1-.6 1.9L7.5 9.8a16 16 0 0 0 6 6l1.5-1.5a2 2 0 0 1 1.9-.6l2.7.5a2 2 0 0 1 1.7 2.7z"/>',
  image:'<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/>',
  eye:'<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
  building:'<rect x="4" y="3" width="16" height="18" rx="1"/><path d="M9 21v-4h6v4M8 7h1m6 0h1M8 11h1m6 0h1"/>',
  checkCircle:'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  users2:'<path d="M16 21v-2a4 4 0 0 0-3-3.9M22 21v-2a4 4 0 0 0-3-3.9"/><circle cx="9" cy="7" r="4"/><path d="M2 21v-2a4 4 0 0 1 3-3.9"/>',
  book:'<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
  arrowUp:'<path d="M12 19V5m-7 7 7-7 7 7"/>',
};

localStorage.removeItem('tripsync_token');
const newState = () => ({
  token: sessionStorage.getItem('tripsync_token') || '', user: null, page: 'home',
  selectedTrip: null, selectedGroup: null, selectedDestination: null, selectedProperty: null,
  tripTab: 'overview', adminTab: 'overview', partnerTab: 'overview', tripSearch: '', destinationFilter: 'All', stayFilter: {}, aiTurns: [], aiConversation: null, budgetResult: null, compareResult: null, compromisePlan: null, compromiseTripId: null,
});
let state = newState();
let opsStream;
let tripStream;
let renderVersion = 0;
const $ = (sel, root=document) => root.querySelector(sel);
const $$ = (sel, root=document) => [...root.querySelectorAll(sel)];
const esc = (v='') => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icon = (name, size=17) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name]||ICONS.compass}</svg>`;
const initials = (name='?') => name.split(/\s+/).filter(Boolean).slice(0,2).map(w=>w[0]).join('').toUpperCase();
const money = (value, currency='INR', fractionDigits=0) => new Intl.NumberFormat('en-IN',{style:'currency',currency,maximumFractionDigits:fractionDigits}).format(Number(value)||0);
const dateFmt = (value, opts={month:'short',day:'numeric'}) => { if(!value) return 'Dates flexible'; const text=String(value); const d=new Date(/^\d{4}-\d{2}-\d{2}$/.test(text)?`${text}T12:00:00`:text); return isNaN(d)?'Date unavailable':new Intl.DateTimeFormat('en-IN',opts).format(d); };
const imageUrl = value => /^https:\/\//i.test(value||'') ? esc(value) : '';
const relativeTime = value => { const d=new Date(value||Date.now()); const days=Math.max(0,Math.floor((Date.now()-d)/86400000)); return days===0?'Today':days===1?'Yesterday':`${days} days ago`; };
const roleTitle = role => ({traveller:'Traveller',partner:'Property partner',admin:'Administrator',suspended:'Suspended'}[role]||'Traveller');
const AI_PLANNER_TITLE = 'Plan with AI';
const titleMap = {home:'Overview',trips:'My trips','trip-detail':'Trip workspace',groups:'Travel groups','group-detail':'Group details',discover:'Destination discovery','destination-detail':'Destination details',stays:'Stay search','property-detail':'Stay details',concierge:AI_PLANNER_TITLE,budget:'Budget intelligence',documents:'Document vault',notifications:'Notifications',observability:'System & MFE ops',settings:'Profile & settings',partner:'Partner workspace',admin:'Admin console',about:'About TripSync',privacy:'Privacy',terms:'Terms'};
const menuItems = [
  {id:'home',name:'Overview',icon:'home',primary:true}, {id:'trips',name:'My trips',icon:'plane',primary:true},
  {id:'groups',name:'Groups',icon:'users',primary:true}, {id:'discover',name:'Discover',icon:'map',primary:true},
  {id:'stays',name:'Stays',icon:'bed'}, {id:'concierge',name:AI_PLANNER_TITLE,icon:'spark'}, {id:'budget',name:'Budget planner',icon:'wallet'},
  {id:'documents',name:'Documents',icon:'file'}, {id:'notifications',name:'Notifications',icon:'bell'}, {id:'observability',name:'System & MFE',icon:'shield',adminOnly:true}, {id:'settings',name:'Settings',icon:'settings'},
];
const visibleMenuItems = () => menuItems.filter(item => !item.adminOnly || state.user?.role === 'admin');

async function api(path, options={}) {
  const headers = new Headers(options.headers || {});
  const token = state.token;
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData) && typeof options.body !== 'string') {
    headers.set('Content-Type','application/json'); options.body=JSON.stringify(options.body);
  }
  const response = await fetch(`${API}${path}`, {...options, headers});
  let data;
  const type=response.headers.get('content-type')||'';
  if(type.includes('application/json')) data=await response.json(); else data=await response.text();
  if(!response.ok) {
    if(response.status===401 && token && token===state.token && !path.includes('/auth/login')) signOut(false);
    const message=typeof data==='object'?(data.detail||data.message||`Request failed (${response.status})`):`Request failed (${response.status})`;
    throw new Error(typeof message==='string'?message:JSON.stringify(message));
  }
  return data;
}

function toast(message, type='success') {
  const node=document.createElement('div'); node.className=`toast ${type==='error'?'error':''}`;
  node.innerHTML=`${icon(type==='error'?'close':'checkCircle',16)}<span>${esc(message)}</span>`;
  $('#toast-region').append(node); setTimeout(()=>node.remove(),4200);
}
function imageBlock(url, alt, extra='') {
  const src=imageUrl(url);
  return `<div class="place-image ${extra}">${src?`<img src="${src}" alt="${esc(alt)}" loading="lazy">`:''}</div>`;
}
function badge(status) {
  const type=['dropped','rejected','not_interested','suspended'].includes(status)?'red':(['pending','maybe','interest'].includes(status)?'gold':(['confirmed','approved','active','interested','organizer','completed'].includes(status)?'':'gray'));
  return `<span class="badge ${type}">${esc(String(status||'draft').replaceAll('_',' '))}</span>`;
}
function empty(title, body, action='', actionLabel='Get started', iconName='compass') {
  return `<div class="empty-state"><div><div class="empty-icon">${icon(iconName,21)}</div><h3>${esc(title)}</h3><p>${esc(body)}</p>${action?`<button class="button small" data-action="${esc(action)}">${icon('plus',14)} ${esc(actionLabel)}</button>`:''}</div></div>`;
}
function pageHead(kicker,title,subtitle,action='',label='') {
  const detailIcons = {'trip-detail':'plane','group-detail':'users','destination-detail':'map','property-detail':'bed','partner':'building','admin':'shield','invite':'link'};
  const mark = detailIcons[state.page] || menuItems.find(item => item.id === state.page)?.icon || 'compass';
  return `<header class="page-head">
    <div class="page-head-copy"><div class="eyebrow">${icon(mark,13)} ${esc(kicker)}</div><h1>${esc(title)}</h1><p class="page-subtitle">${esc(subtitle)}</p></div>
    <div class="page-head-side${action?'':' stamp-only'}">${action?`<button class="button" data-action="${esc(action)}">${icon(action.startsWith('open-')?'arrow':'plus',15)} ${esc(label)}</button>`:''}${pageStamp(mark)}</div>
  </header>`;
}
function pageStamp(symbol) {
  return `<span class="page-stamp" aria-hidden="true">${icon(symbol,25)}<span>TRIPSYNC</span></span>`;
}
function cardImage(url, alt, heightClass='') {
  const src=imageUrl(url); return `<div class="place-image ${heightClass}">${src?`<img src="${src}" alt="${esc(alt)}" loading="lazy">`:''}</div>`;
}
function avatar(name, color='') { return `<span class="avatar ${color}">${esc(initials(name))}</span>`; }

const landingPlaces = [
  { slug:'munnar', name:'Munnar', region:'Kerala · The tea hills', image:'/assets/landing-munnar.webp', color:'mint' },
  { slug:'jaipur', name:'Jaipur', region:'Rajasthan · The Pink City', image:'https://images.unsplash.com/photo-1603262110263-fb0112e7cc33?auto=format&fit=crop&w=700&q=80', color:'blue' },
  { slug:'goa', name:'South Goa', region:'Goa · The slow coast', image:'https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?auto=format&fit=crop&w=700&q=80', color:'yellow' },
];

function renderLanding() {
  const features = [
    ['spark', 'Find somewhere new', 'Get place picks and a day-by-day plan that fits your group.', 'concierge'],
    ['wallet', 'Split without the maths', 'Keep receipts in local currencies and see who owes what.', 'trips'],
    ['shield', 'Keep tickets handy', 'Share documents with your trip group and save encrypted offline copies.', 'documents'],
  ];
  $('#app').innerHTML = `<div class="travel-landing" id="landing-top">
    <header class="travel-nav travel-wrap">
      <a class="travel-brand" href="#landing-top" aria-label="TripSync home">${icon('compass',25)} TripSync<span>.</span></a>
      <nav aria-label="Explore TripSync"><a href="#landing-destinations">Destinations</a><a href="#landing-features">How it works</a></nav>
      <button class="travel-button travel-outline" type="button" data-action="auth-toggle" data-register="false">Sign in ${icon('arrow',15)}</button>
    </header>
    <main>
      <section class="travel-hero" aria-labelledby="landing-title">
        <div class="travel-hero-inner travel-wrap">
          <span class="travel-sticker travel-sticker-map" aria-hidden="true">${icon('map',30)}</span>
          <span class="travel-sticker travel-sticker-plane" aria-hidden="true">${icon('plane',34)}</span>
          <span class="travel-sticker travel-sticker-camera" aria-hidden="true">${icon('image',29)}</span>
          <span class="travel-sticker travel-sticker-heart" aria-hidden="true">${icon('heart',27)}</span>
          <div class="travel-kicker">${icon('spark',13)} THE GROUP TRIP, SORTED</div>
          <h1 id="landing-title">Big trip energy.<br><span>One shared plan.</span></h1>
          <p>Find places you’ll all love, build the itinerary, and keep tickets and shared costs together.</p>
          <div class="travel-ctas">
            <button class="travel-button travel-primary" type="button" data-action="landing-auth" data-register="true" data-next="concierge">${AI_PLANNER_TITLE} ${icon('arrow',17)}</button>
            <a class="travel-button travel-outline" href="#landing-destinations">Explore destinations</a>
          </div>
          <figure class="travel-hero-postcard">
            <img src="https://images.unsplash.com/photo-1464822759023-fed622ff2c3b?auto=format&amp;fit=crop&amp;w=1120&amp;q=82" alt="Sunlight over a mountain range" fetchpriority="high">
            <figcaption><span>POSTCARD 01</span> The next adventure is yours. ${icon('spark',16)}</figcaption>
            <span class="travel-round-stamp" aria-hidden="true">${icon('compass',29)}<span>GO TOGETHER</span></span>
          </figure>
        </div>
      </section>
      <section class="travel-strip" id="landing-features" aria-label="How TripSync works">
        <div class="travel-wrap travel-features">${features.map(([symbol,title,copy,next], index) => `
          <article><span class="travel-feature-icon">${icon(symbol,21)}</span><div><h2>${esc(title)}</h2><p>${esc(copy)}</p>
          <button type="button" data-action="landing-auth" data-next="${next}">0${index+1} · Try it ${icon('arrow',13)}</button></div></article>`).join('')}</div>
      </section>
      <section id="landing-destinations" class="travel-destinations">
        <div class="travel-wrap">
          <div class="travel-kicker">${icon('pin',15)} POSTCARDS FROM INDIA</div>
          <h2>Pick your kind of getaway.</h2>
          <p>From breezy beaches to hill-country mornings, start with a place and make it yours.</p>
          <div class="travel-postcard-grid">${landingPlaces.map(place => `
            <button type="button" class="travel-place travel-${place.color}" data-action="landing-auth" data-destination="${place.slug}">
              <img src="${esc(place.image)}" loading="lazy" alt="">
              <span class="travel-place-copy"><span><small>${esc(place.region)}</small><strong>${esc(place.name)}</strong></span><span class="travel-place-arrow">${icon('arrow',20)}</span></span>
            </button>`).join('')}</div>
        </div>
      </section>
    </main>
    <footer class="travel-footer"><div class="travel-wrap">
      <a class="travel-brand" href="#landing-top">${icon('compass',22)} TripSync<span>.</span></a>
      <a href="/offline.html">${icon('shield',15)} Open encrypted offline vault</a>
      <button type="button" class="travel-button travel-outline" data-action="auth-toggle" data-register="true">Create an account ${icon('arrow',15)}</button>
    </div></footer>
  </div>`;
}

function renderAuth(register=false) {
  const forPlanner = state.afterAuth?.page === 'concierge';
  const heading = forPlanner
    ? (register ? 'Create your account' : 'Sign in to continue')
    : (register ? 'Start planning together' : 'Sign in to TripSync');
  const subtitle = forPlanner
    ? (register ? 'Create a TripSync account to open the trip planner.' : 'Sign in to open the trip planner.')
    : (register ? 'Create a traveller account. You can skip preferences and add them later.' : 'Your group plans, trip decisions and saved ideas are ready when you are.');
  const authForm = `<div class="auth-form-wrap">
      ${forPlanner?'':`<button class="link-button" style="margin-bottom:20px" type="button" data-action="show-landing">${icon('back',14)} Back to TripSync</button><div class="eyebrow">${register?'Create your account':'Welcome back'}</div>`}
      <h2 tabindex="-1">${heading}</h2><p class="auth-subtitle">${subtitle}</p>
      <form class="auth-form" data-form="${register?'register':'login'}">${register?`<div class="field"><label for="auth-name">Full name</label><input id="auth-name" name="name" required minlength="2" maxlength="100" autocomplete="name" placeholder="Your name"></div>`:''}
      <div class="field"><label for="auth-email">Email address</label><input id="auth-email" name="email" required type="email" autocomplete="email" placeholder="you@example.com"></div>
      <div class="field"><label for="auth-password">Password</label><input id="auth-password" name="password" required type="password" minlength="8" maxlength="128" autocomplete="${register?'new-password':'current-password'}" placeholder="At least 8 characters"></div>
      ${!register?`<button type="button" class="link-button" data-action="password-reset" style="justify-self:end">Forgot password?</button>`:''}
      <button type="submit" class="button" style="width:100%;margin-top:4px">${register?'Create account':'Sign in'} ${icon('arrow',14)}</button></form>
      <div class="auth-bottom">${register?'Already have an account?':'New to TripSync?'} <button data-action="auth-toggle" data-register="${!register}">${register?'Sign in':'Create an account'}</button></div><p class="small-muted" style="text-align:center;margin-top:13px"><a class="link-button" href="/offline.html">Open encrypted offline travel vault</a></p>
    </div>`;
  $('#app').innerHTML = forPlanner ? `<div class="ai-auth">
    <header class="travel-nav travel-wrap">
      <span class="travel-brand">${icon('compass',25)} TripSync<span>.</span></span>
      <button type="button" class="travel-button travel-outline" data-action="show-landing">${icon('back',14)} Back to TripSync</button>
    </header>
    <main class="travel-hero">
      <div class="travel-wrap ai-auth-inner">
        <div class="travel-kicker">${icon('spark',13)} YOUR AI TRIP PLANNER</div>
        <h1>${AI_PLANNER_TITLE}</h1>
        <p>Get place ideas and a day-by-day plan that fits your group.</p>
        ${authForm}
      </div>
    </main>
  </div>` : `<main class="auth-shell">
    <section class="auth-art"><div class="brand"><span class="brand-mark">${icon('compass',20)}</span><span>Trip<em>Sync.</em></span></div>
      <div class="auth-art-copy"><div class="eyebrow">${icon('spark',13)} The group trip, sorted</div><h1>Good trips start with a shared plan.</h1><p>Bring your itinerary, tickets and shared costs together. Leave room for the good surprises.</p></div>
      <figure class="auth-postcard"><img src="/assets/landing-munnar.webp" alt="Rolling tea fields in Munnar" width="900" height="675"><figcaption>Munnar · From the TripSync postcard collection</figcaption>${pageStamp('map')}</figure>
    </section>
    <section class="auth-panel">${authForm}</section>
  </main>`;
  $('.auth-form-wrap h2')?.focus({preventScroll:true});
}

function selectStartingPage() {
  const invite=location.pathname.match(/^\/invite\/(group|trip)\/([^/]+)$/);
  if(invite){state.inviteType=invite[1];state.inviteToken=invite[2];state.page='invite';return;}
  if(state.afterAuth?.destination){state.selectedDestination=state.afterAuth.destination;state.page='destination-detail';}
  else state.page=state.afterAuth?.page||'home';
  state.afterAuth=null;
}

function signOut(showToast=true) {
  const old=state.token;
  sessionStorage.removeItem('tripsync_token');
  state=newState();
  renderVersion++;
  clearInterval(pollTimer);
  opsStream?.abort();
  stopTripStream();
  closeModal();
  if(old && showToast) fetch(`${API}/auth/logout`,{method:'POST',headers:{Authorization:`Bearer ${old}`}}).catch(()=>{});
  if(showToast){toast('Signed out on this tab.');history.replaceState({},'','/');renderLanding();}
  else renderAuth(false);
}

function stopTripStream() {
  tripStream?.controller.abort();
  tripStream = null;
}

function renderTripLiveStatus() {
  const banner = $('#trip-live-status');
  if (!banner) return;
  banner.querySelector('span').textContent = state.tripLiveDirty
    ? 'Someone changed the itinerary or shared costs. Refresh to see the latest.'
    : tripStream?.connected ? 'Listening for group changes.' : 'Connecting to live updates…';
  banner.querySelector('button').hidden = !state.tripLiveDirty;
}

async function startTripStream(tripId) {
  if (tripStream?.tripId === tripId) {
    renderTripLiveStatus();
    return;
  }
  stopTripStream();
  const stream = { tripId, controller: new AbortController(), connected: false, connectedBefore: false };
  tripStream = stream;
  const { signal } = stream.controller;
  renderTripLiveStatus();
  try {
    while (!signal.aborted) {
      try {
        const response = await fetch(`${API}/trips/${tripId}/events`, {
          headers: { Authorization: `Bearer ${state.token}` }, signal,
        });
        if ([401, 403, 404].includes(response.status)) {
          stopTripStream();
          const banner = $('#trip-live-status');
          if (banner) banner.querySelector('span').textContent = 'Live updates are unavailable for this session.';
          return;
        }
        if (response.ok && response.body) {
          const reader = response.body.getReader();
          const decoder = new TextDecoder();
          let buffer = '';
          try {
            for (;;) {
              const { done, value } = await reader.read();
              if (done || signal.aborted) break;
              buffer += decoder.decode(value, { stream: true });
              let end;
              while ((end = buffer.indexOf('\n\n')) !== -1) {
                const frame = buffer.slice(0, end);
                buffer = buffer.slice(end + 2);
                if (frame.startsWith('event: connected')) {
                  if (stream.connectedBefore) state.tripLiveDirty = true;
                  stream.connected = stream.connectedBefore = true;
                } else if (frame.startsWith('data: ')) {
                  state.tripLiveDirty = true;
                }
                renderTripLiveStatus();
              }
            }
          } finally {
            reader.releaseLock();
          }
        }
      } catch {
        // A network interruption is recoverable. Refresh canonical data after reconnect.
      }
      if (signal.aborted) break;
      stream.connected = false;
      renderTripLiveStatus();
      await new Promise(resolve => window.setTimeout(resolve, 3000));
    }
  } finally {
    if (tripStream === stream) tripStream = null;
  }
}

async function toggleOpsStream() {
  if (opsStream) {
    opsStream.abort();
    return;
  }
  const controller = new AbortController();
  opsStream = controller;
  const button = $('#sse-toggle-btn');
  const status = $('#sse-live-status');
  button.textContent = 'Disconnect SSE';
  status.textContent = 'Connecting…';
  let finalStatus = 'Live stream disconnected.';
  try {
    const response = await fetch(`${API}/events/stream`, {
      headers: { Authorization: `Bearer ${state.token}` },
      signal: controller.signal,
    });
    if (!response.ok || !response.body) {
      finalStatus = 'The live stream requires an active admin session.';
      return;
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    try {
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let end;
        while ((end = buffer.indexOf('\n\n')) !== -1) {
          const frame = buffer.slice(0, end);
          buffer = buffer.slice(end + 2);
          if (frame.startsWith('event: connected')) status.textContent = 'Live event stream connected.';
          if (frame.startsWith('data: ')) {
            const event = JSON.parse(frame.slice(6));
            status.textContent = `Latest event: ${event.event_type}`;
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  } catch {
    if (!controller.signal.aborted) finalStatus = 'Live stream unavailable. Try connecting again.';
  } finally {
    controller.abort();
    if (opsStream === controller) opsStream = null;
    button.textContent = 'Connect Live SSE';
    status.textContent = finalStatus;
  }
}

function navButton(item, active, unread) {
  return `<button class="nav-link ${active?'active':''} ${item.primary?'mobile-primary':''}" data-page="${item.id}" aria-label="${esc(item.name)}" title="${esc(item.name)}"${active?' aria-current="page"':''}>${icon(item.icon,17)}<span class="nav-text">${esc(item.name)}</span>${item.id==='notifications'&&unread?`<span class="nav-count">${unread}</span>`:''}</button>`;
}
function shell(content, unread=0) {
  const activePage=state.page==='trip-detail'?'trips':state.page==='group-detail'?'groups':state.page==='destination-detail'?'discover':state.page==='property-detail'?'stays':state.page;
  const tripCount=state.dashboardData?.trips?.filter(x=>!['completed','dropped'].includes(x.status)).length||0;
  $('#app').innerHTML=`<div class="app-shell"><aside class="sidebar"><div class="brand"><span class="brand-mark">${icon('compass',20)}</span><span class="brand-word">Trip<em>Sync.</em></span></div>
    <div class="nav-label">Your workspace</div><nav class="nav-stack" aria-label="Main navigation">${visibleMenuItems().map(x=>navButton(x,activePage===x.id,unread)).join('')}
      ${state.user?.role==='partner'?navButton({id:'partner',name:'Partner portal',icon:'building'},activePage==='partner',unread):''}
      ${state.user?.role==='admin'?navButton({id:'admin',name:'Admin console',icon:'shield'},activePage==='admin',unread):''}
    </nav><div class="sidebar-spacer"></div>
    ${tripCount?`<div class="trip-mini"><div class="eyebrow">In the works</div><div class="trip-mini-title">${esc(state.dashboardData.trips.find(x=>!['completed','dropped'].includes(x.status))?.name||'Your next trip')}</div><div class="trip-mini-sub">${tripCount} active plan${tripCount===1?'':'s'}</div><div class="trip-mini-progress"><span style="width:${Math.min(90,24+tripCount*13)}%"></span></div></div>`:''}
    <div class="side-user"><span class="avatar green">${esc(initials(state.user?.name||'TS'))}</span><div class="side-user-info"><div class="side-user-name">${esc(state.user?.name)}</div><div class="side-user-role">${esc(roleTitle(state.user?.role))}</div></div><button class="icon-button more-user" data-action="signout" title="Sign out" aria-label="Sign out">${icon('logout',15)}</button></div>
  </aside>
  <header class="topbar"><div class="topbar-location"><span class="crumb" aria-hidden="true">TripSync /</span><span class="topbar-title">${esc(titleMap[state.page]||'Workspace')}</span></div><div class="topbar-actions"><span class="role-label">${esc(roleTitle(state.user?.role))}</span>
    <button class="icon-button" data-page="notifications" aria-label="Notifications">${icon('bell',17)}${unread?'<span class="dot"></span>':''}</button>
    <button class="role-pill" data-action="signout">${icon('logout',14)} Sign out</button>
    <button class="icon-button mobile-menu" data-action="open-more" aria-label="More pages">${icon('menu',17)}</button>
  </div></header><main class="main"><div class="page">${content}</div><div class="footer-note">Local development workspace · Sample listings and planning ranges are illustrative. Confirm rates, availability, routes and weather with providers. <button class="link-button" data-page="privacy">Privacy</button> · <button class="link-button" data-page="terms">Terms</button> · <button class="link-button" data-page="about">About</button></div></main></div>`;
}

async function start() {
  if('serviceWorker' in navigator)navigator.serviceWorker.register('/service-worker.js').catch(()=>{});
  if(!state.token){if(location.pathname.startsWith('/invite/'))renderAuth(false);else renderLanding();return;}
  try { state.user=await api('/auth/me'); selectStartingPage();await renderPage();pollNotifications(); }
  catch { signOut(false); }
}
let pollTimer;
function pollNotifications(){clearInterval(pollTimer);pollTimer=setInterval(async()=>{if(!state.token)return;try{const rows=await api('/notifications');const unread=rows.filter(x=>!x.read).length;const badgeEl=$('.topbar-actions .dot');if(unread&&!badgeEl){const b=document.createElement('span');b.className='dot';$('.topbar-actions .icon-button[data-page="notifications"]')?.append(b)}else if(!unread)badgeEl?.remove()}catch{}},45000);}

async function renderPage() {
  const version = ++renderVersion;
  opsStream?.abort();
  if (state.page !== 'trip-detail' || tripStream?.tripId !== state.selectedTrip) {
    stopTripStream();
    state.tripLiveDirty = false;
  }
  if(!state.user){renderAuth();return;}
  $('#app').innerHTML=`<div class="loading"><span class="spinner"></span></div>`;
  try {
    const unreadRows=await api('/notifications').catch(()=>[]); const unread=unreadRows.filter(x=>!x.read).length;
    let content='';
    switch(state.page){
      case 'home': content=await renderHome();break;
      case 'trips': content=await renderTrips();break;
      case 'trip-detail': content=await renderTripDetail();break;
      case 'groups': content=await renderGroups();break;
      case 'group-detail': content=await renderGroupDetail();break;
      case 'discover': content=await renderDiscover();break;
      case 'destination-detail': content=await renderDestinationDetail();break;
      case 'stays': content=await renderStays();break;
      case 'property-detail': content=await renderPropertyDetail();break;
      case 'concierge': content=renderConcierge();break;
      case 'budget': content=renderBudget();break;
      case 'documents': content=await renderDocuments();break;
      case 'notifications': content=await renderNotifications();break;
      case 'observability': content=await renderObservability();break;
      case 'invite': content=await renderInvite();break;
      case 'settings': content=renderSettings();break;
      case 'partner': content=await renderPartner();break;
      case 'admin': content=await renderAdmin();break;
      case 'about': content=renderLegal('about');break;
      case 'privacy': content=renderLegal('privacy');break;
      case 'terms': content=renderLegal('terms');break;
      default: content=await renderHome();
    }
    if (version === renderVersion && state.user) {
      shell(content,unread);
      if (state.page === 'trip-detail' && $('#trip-live-status')) startTripStream(state.selectedTrip);
      else stopTripStream();
    }
  } catch(err) {
    if (version === renderVersion && state.user) shell(`${pageHead('Workspace','That didn’t load','The page could not get the information it needs. Try again when your connection is back.')}<div class="callout red">${icon('close',16)} ${esc(err.message)}</div><button class="button" data-action="refresh-page" style="margin-top:15px">Try again</button>`,0);
  }
}
function go(page){state.page=page; if(page!=='trip-detail')state.selectedTrip=null;if(page!=='group-detail')state.selectedGroup=null;if(page!=='destination-detail')state.selectedDestination=null;if(page!=='property-detail')state.selectedProperty=null;history.replaceState({},'',`/${page==='home'?'':page}`);renderPage();}

async function renderHome(){
  const data=await api('/dashboard');state.dashboardData=data;
  if(state.user.role==='partner')return `<div class="callout blue">${icon('building',16)} You’re signed in to the partner workspace. <button class="link-button" data-page="partner">Open partner portal</button></div>${pageHead('Partner workspace',`Welcome, ${state.user.name.split(' ')[0]}`,'Manage your listing, keep contact details current and review the engagement your property receives.','open-partner','Open portal')}`;
  if(state.user.role==='admin')return `${pageHead('Platform overview','A clear view of the community','Review partner applications, property listings, destination reviews and reported content.','open-admin','Open admin console')}<div class="stats-grid">${stat('users','Accounts',data.user.role==='admin'?'Admin':'Ready','', 'blue')}${stat('building','Partner approvals',data.pending_approvals||0,'Waiting for review','orange')}${stat('plane','Trip plans',data.trips.length,'Visible to your account','')}${stat('shield','Review queue','Open','Moderation tools','yellow')}</div><div class="card card-pad"><div class="section-head"><h2>Platform controls</h2></div><p class="page-subtitle">Admin actions are role-protected in the API. Use the console to review partners, listing submissions, reviews and reports.</p><button class="button" data-page="admin" style="margin-top:16px">Open moderation queue ${icon('arrow',14)}</button></div>`;
  const active=data.trips.filter(x=>!['completed','dropped'].includes(x.status));
  const next=active[0]; const tripDays=next?.itinerary?.slice(0,3)||[];
  const group=data.groups[0];
  return `${pageHead(`${new Intl.DateTimeFormat('en-IN',{weekday:'long',month:'long',day:'numeric'}).format(new Date()).toUpperCase()}`,`Hello, ${esc(state.user.name.split(' ')[0])}.`,`Gather your people, make a few decisions and let the trip take shape.`,'create-trip','Plan a trip')}
  <div class="stats-grid">${stat('plane','Active trip plans',active.length,'Across your invited trips','')}${stat('users','Travel groups',data.groups.length,'Your reusable circles','blue')}${stat('checkCircle','People interested',active.reduce((n,x)=>n+(x.counts?.interested||0),0),'On current trip plans','orange')}${stat('bell','Needs your attention',data.unread_notifications,'Unread notifications','yellow')}</div>
  <div class="dashboard-grid"><div>${next?`<div class="hero-trip"><div class="eyebrow">Your next shared plan · ${esc(next.destination||'Destination open')}</div><h2>${esc(next.name)}</h2><p>${icon('calendar',13)} ${dateFmt(next.start_date)}${next.end_date?` – ${dateFmt(next.end_date,{month:'short',day:'numeric',year:'numeric'})}`:''} &nbsp; · &nbsp; ${next.counts.interested} interested so far</p><button class="button small" data-action="open-trip" data-id="${next.id}">Open trip workspace ${icon('arrow',13)}</button></div>`:empty('There’s room for a first trip','Create a shared plan, invite a group and see who is interested.','create-trip','Create your first trip','plane')}
    <div class="section-head" style="margin-top:25px"><h2>Recent activity</h2><button class="link-button" data-page="notifications">All notifications ${icon('arrow',12)}</button></div><div class="card">${data.unread_notifications?`<div class="card-pad small-muted">You have <strong>${data.unread_notifications} unread update${data.unread_notifications===1?'':'s'}</strong> from your groups. <button class="link-button" data-page="notifications">Take a look</button></div>`:`<div class="card-pad small-muted">You’re up to date. Group activity will appear here as plans change.</div>`}</div>
  </div><aside><div class="card hero-side"><div class="section-head"><h3 style="margin:0">${esc(group?.name||'Your travel circle')}</h3><button class="link-button" data-page="groups">View</button></div><p class="small-muted">${esc(group?.description||'Create a reusable group for people you like to travel with.')}</p><div class="member-stack">${(group?.members||[]).filter(x=>x.status==='active').slice(0,4).map((m,i)=>avatar(m.name,['green','blue','orange'][i%3])).join('')}${group?.members?.length>4?`<span class="more">+${group.members.length-4}</span>`:''}</div><div class="progress-row"><span>${group?.members?.filter(x=>x.status==='active').length||0} active members</span><span>${group?.pending_count||0} invited</span></div><div class="progress"><span style="width:${Math.max(12,Math.min(100,(group?.active_count||0)*18))}%"></span></div><button class="button secondary small" data-action="open-group" data-id="${group?.id||''}" style="width:100%;margin-top:15px">Open group</button></div>
    <div class="card card-pad" style="margin-top:15px"><div class="eyebrow">Coming up in the plan</div><div class="timeline-list" style="margin-top:14px">${tripDays.length?tripDays.map(it=>`<div class="timeline-row"><div class="timeline-time">Day ${it.day}<br>${esc(it.time||'—')}</div><div><div class="timeline-title">${esc(it.title)}</div><div class="timeline-meta">${esc(it.location||next.destination||'Location to confirm')}</div></div></div>`).join(''):`<div class="small-muted">Add a suggestion to your trip itinerary to get started.</div>`}</div></div>
    <div class="callout blue" style="margin-top:15px">${icon('shield',15)} Cancelling a TripSync plan never cancels a booking made separately with a provider.</div>
  </aside></div>`;
}
function stat(iconName,label,value,note,color=''){return `<div class="stat-card"><span class="stat-icon ${color}">${icon(iconName,16)}</span><div><div class="stat-label">${esc(label)}</div><div class="stat-value">${esc(value)}</div><div class="stat-note">${esc(note)}</div></div></div>`;}

async function renderTrips(){
  const trips=await api('/trips');
  const filtered=trips.filter(t=>`${t.name} ${t.destination}`.toLowerCase().includes(state.tripSearch.toLowerCase()));
  return `${pageHead('Group travel, in one place','My trips','See what’s being planned, who’s interested and what still needs a decision.','create-trip','Create trip')}
  <div class="toolbar"><div class="search-field">${icon('search',15)}<input id="trip-search" value="${esc(state.tripSearch)}" placeholder="Search by trip or destination" aria-label="Search trips"></div><select id="trip-status-filter" aria-label="Filter trips by status"><option value="all">Every status</option>${['interest','confirmed','planning','upcoming','ongoing','completed','dropped'].map(s=>`<option value="${s}">${s[0].toUpperCase()+s.slice(1)}</option>`).join('')}</select></div>
  <div class="trip-list" id="trip-list">${filtered.length?filtered.map(t=>tripRow(t)).join(''):empty('No trips match that search','Try a different trip name, or create a new shared plan.','create-trip','Create a trip','plane')}</div>
  <div class="callout blue" style="margin-top:17px">${icon('shield',15)} A trip status tracks your group plan. It does not create, modify or cancel reservations made outside TripSync.</div>`;
}
function tripRow(t){const counts=t.counts||{};return `<article class="trip-row"><div><div class="trip-name">${esc(t.name)}</div><div class="trip-detail">${esc(t.destination||'Destination undecided')} · ${esc(t.departure||'Departure not set')}</div></div><div class="trip-date-col"><div class="trip-col-label">Proposed dates</div><div class="trip-detail">${dateFmt(t.start_date)}${t.end_date?` – ${dateFmt(t.end_date)}`:''}</div></div><div class="trip-status-col"><div class="trip-col-label">Responses</div><div class="trip-detail"><strong>${counts.interested||0}</strong> interested · ${counts.maybe||0} maybe</div></div><div style="display:flex;align-items:center;gap:9px">${badge(t.status)}<button class="button secondary tiny" data-action="open-trip" data-id="${t.id}">Open</button></div></article>`;}

async function renderTripDetail(){
  if(!state.selectedTrip){go('trips');return '';}
  state.tripLiveDirty = false;
  const trip=await api(`/trips/${state.selectedTrip}`);state.tripData=trip;
  if (!trip.workspace_access) {
    const closed = ['completed','dropped'].includes(trip.status);
    return `<button class="link-button" data-page="trips">All trips</button>
      ${pageHead('Trip preview',trip.name,trip.destination)}
      <div class="card card-pad"><p>The organiser must invite you before you can access the itinerary, expenses and documents.</p>
      <p>Your response: ${esc(trip.my_interest?.replaceAll('_',' ') || 'No response yet')}</p>
      ${closed ? '' : [['interested','I’m interested'],['maybe','Maybe'],['not_interested','Can’t make it']].map(([interest,label])=>`<button class="button secondary small" data-action="interest" data-id="${trip.id}" data-value="${interest}">${label}</button>`).join(' ')}</div>`;
  }
  const tabs=['overview','participants','itinerary','polls','expenses','discussion'];
  const content=state.tripTab==='overview'?tripOverview(trip):state.tripTab==='participants'?tripParticipants(trip):state.tripTab==='itinerary'?tripItinerary(trip):state.tripTab==='polls'?tripPolls(trip):state.tripTab==='discussion'?await tripDiscussion(trip):await tripExpenses(trip);
  const bannerActions=trip.owner_id===state.user.id?`<button class="button secondary small" data-action="duplicate-trip" data-id="${trip.id}">Duplicate plan</button>`:'';
  return `<button class="link-button" data-page="trips" style="margin-bottom:15px">${icon('back',13)} All trips</button><div class="trip-detail-banner"><div><div class="eyebrow">${esc(trip.destination||'Destination open')} · ${esc(trip.status)}</div><h1>${esc(trip.name)}</h1><p>${icon('calendar',13)} ${dateFmt(trip.start_date)}${trip.end_date?` – ${dateFmt(trip.end_date,{month:'short',day:'numeric',year:'numeric'})}`:''} &nbsp; · &nbsp; ${money(trip.budget_pp)} per person estimated</p></div><div class="banner-actions">${bannerActions}</div></div>
    ${trip.status==='dropped'?`<div class="callout red" style="margin-bottom:14px">${icon('close',15)} Plan dropped: ${esc(trip.drop_reason)}. Cancelling a TripSync plan does not cancel bookings made independently through external providers.</div>`:''}
    <div class="callout blue" id="trip-live-status"><span role="status">Connecting to live updates…</span><button class="button secondary tiny" data-action="refresh-page" hidden>Refresh trip</button></div>
    <div class="tab-row">${tabs.map(tab=>`<button class="tab-button ${tab===state.tripTab?'active':''}" data-action="trip-tab" data-tab="${tab}">${tab[0].toUpperCase()+tab.slice(1)}${tab==='participants'?` · ${trip.counts?.invited||0}`:''}</button>`).join('')}</div>${content}`;
}
function tripOverview(t){const interested=t.counts?.interested||0,minimum=t.minimum_size;const canManage=t.owner_id===state.user.id;const itinerary=t.itinerary||[];
  return `<div class="two-column"><div class="grid"><div class="card card-pad"><div class="section-head"><h2>Trip pulse</h2>${badge(t.status)}</div><p class="small-muted">${esc(t.description||'Your group’s shared trip plan. Add a destination, dates and a few ideas when you’re ready.')}</p><div class="progress-row"><span>Interested participants</span><strong>${interested} of ${minimum} minimum</strong></div><div class="progress"><span style="width:${Math.min(100,interested/minimum*100)}%"></span></div><div class="member-stack" style="margin-top:14px">${t.members.filter(x=>x.workspace_access && ['interested','organizer'].includes(x.interest)).slice(0,5).map((x,i)=>avatar(x.name,['green','blue','orange'][i%3])).join('')}<span class="small-muted" style="margin-left:7px">${interested} interested · ${t.counts?.maybe||0} maybe</span></div></div>
    <div class="card card-pad"><div class="section-head"><h2>Next itinerary ideas</h2><button class="link-button" data-action="trip-tab" data-tab="itinerary">See itinerary</button></div>${itinerary.slice(0,3).length?`<div class="timeline-list">${itinerary.slice(0,3).map(x=>`<div class="timeline-row"><div class="timeline-time">Day ${x.day}<br>${esc(x.time||'—')}</div><div><div class="timeline-title">${esc(x.title)}</div><div class="timeline-meta">${esc(x.location||'Place to confirm')} · ${money(x.cost||0)}</div></div></div>`).join('')}</div>`:`<p class="small-muted">Suggest a first stop, meal or activity. Your group can vote on the idea.</p><button class="button secondary small" data-action="trip-tab" data-tab="itinerary">Add an idea</button>`}</div></div>
    <aside class="grid"><div class="card card-pad"><div class="section-head"><h3 style="margin:0">The details</h3></div><div class="budget-row"><span>Departure</span><strong>${esc(t.departure||'Not set')}</strong></div><div class="budget-row"><span>Accommodation</span><strong>${esc(t.accommodation||'Any')}</strong></div><div class="budget-row"><span>Group size</span><strong>${esc(t.expected_size)} people</strong></div><div class="budget-row"><span>Response by</span><strong>${dateFmt(t.deadline,{month:'short',day:'numeric',year:'numeric'})}</strong></div><div class="budget-row"><span>Plan budget</span><strong>${money(t.budget_pp)} / person</strong></div>${t.group_id?`<button class="link-button" data-action="open-group" data-id="${t.group_id}" style="margin-top:12px">${icon('users',13)} Open linked group</button>`:''}</div>
    ${canManage&&!['dropped','completed'].includes(t.status)?`<div class="card card-pad"><h3>Organiser actions</h3><p class="small-muted">Confirm when enough people are interested, move the lifecycle forward or close the shared plan.</p><div class="grid" style="gap:8px">${['interest','draft'].includes(t.status)?`<button class="button small" data-action="confirm-trip" data-id="${t.id}">${icon('check',13)} Confirm trip</button>`:''}<button class="button secondary small" data-action="extend-trip" data-id="${t.id}">${icon('calendar',13)} Extend response deadline</button>${({confirmed:['planning','Start planning'],planning:['upcoming','Mark upcoming'],upcoming:['ongoing','Start trip'],ongoing:['completed','Mark completed']}[t.status])?`<button class="button secondary small" data-action="advance-trip" data-id="${t.id}" data-next="${({confirmed:['planning'],planning:['upcoming'],upcoming:['ongoing'],ongoing:['completed']}[t.status]||[])[0]}">${icon('arrow',13)} ${{confirmed:'Start planning',planning:'Mark upcoming',upcoming:'Start trip',ongoing:'Mark completed'}[t.status]}</button>`:''}<button class="button danger-soft small" data-action="drop-trip" data-id="${t.id}">${icon('close',13)} Drop this plan</button></div></div>`:''}
    ${t.drop_reason?`<div class="callout red">${icon('close',15)} Reason: ${esc(t.drop_reason)}. External bookings are unaffected.</div>`:''}
    </aside></div>`;
}
function tripParticipants(t){const owner=t.owner_id===state.user.id;return `<div class="two-column"><div class="card card-pad"><div class="section-head"><h2>Who’s coming</h2>${owner?`<button class="button small" data-action="invite-trip-member" data-id="${t.id}">${icon('plus',13)} Invite someone</button>`:''}</div><p class="small-muted">Group members are suggested invitees only. Each person still responds to this trip separately.</p>${t.members.map((m,i)=>`<div class="member-line"><div class="member-person">${avatar(m.name,['green','blue','orange'][i%3])}<div><div class="member-name">${esc(m.name)} ${m.role==='organizer'?'<span class="small-muted">· organiser</span>':''}</div><div class="member-email">${owner?esc(m.email):m.user_id===state.user.id?esc(m.email):'Contact details private'}</div></div></div><div style="display:flex;align-items:center;gap:7px">${badge(m.interest)}${m.user_id===state.user.id?'<span class="small-muted">you</span>':''}${owner&&m.share_url?`<button class="button secondary tiny" data-action="copy-url" data-url="${esc(m.share_url)}">${icon('link',11)} Copy invite</button>`:''}</div></div>`).join('')||`<p class="small-muted">No participants yet.</p>`}</div>
    <aside class="card card-pad"><div class="section-head"><h3 style="margin:0">Your response</h3></div><p class="small-muted">Let the organiser know where you stand. You can change this while the plan is open.</p><div class="grid" style="margin-top:13px"><button class="button small" data-action="interest" data-value="interested" data-id="${t.id}">${icon('check',13)} I’m interested</button><button class="button secondary small" data-action="interest" data-value="maybe" data-id="${t.id}">Maybe</button><button class="button secondary small" data-action="interest" data-value="not_interested" data-id="${t.id}">Can’t make it</button></div><div class="divider"></div><p class="small-muted">Current response: <strong>${esc(t.my_interest||'invited')}</strong></p></aside></div>`;}
function tripItinerary(t){
  const days=Array.from(new Set((t.itinerary||[]).map(x=>x.day))).sort((a,b)=>a-b);
  return `<div class="section-head"><div><h2>Shared itinerary</h2><p class="small-muted">Suggestions are collaborative; confirm travel times and operating hours with each provider.</p></div><div style="display:flex;gap:8px;flex-wrap:wrap"><button class="button secondary small" data-action="compromise-planner" data-id="${t.id}">${icon('users',13)} Resolve a split</button><button class="button small" data-action="add-itinerary" data-id="${t.id}">${icon('plus',13)} Suggest an activity</button></div></div>${!t.itinerary?.length?empty('No itinerary ideas yet','Add a place, meal or activity so your group has something to react to.','add-itinerary','Suggest an activity','calendar'):days.map(day=>`<div class="card card-pad" style="margin-bottom:13px"><div class="eyebrow">Day ${day}</div><div class="timeline-list" style="margin-top:10px">${t.itinerary.filter(x=>x.day===day).map(x=>`<div class="timeline-row"><div class="timeline-time">${esc(x.time||'Any time')}</div><div><div class="timeline-title">${esc(x.title)}</div><div class="timeline-meta">${esc(x.location||'Location to decide')} · ${money(x.cost||0)}</div>${x.description?`<p class="small-muted" style="margin:6px 0 0">${esc(x.description)}</p>`:''}<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px"><button class="button secondary tiny" data-action="vote-item" data-id="${x.id}" data-trip="${t.id}">${icon('heart',12)} ${x.votes?.length||0} likes</button><button class="button secondary tiny" data-action="set-reminder" data-id="${x.id}" data-trip="${t.id}">${icon('bell',12)} Remind group</button>${x.url?`<a class="link-button" href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">More info ${icon('arrow',11)}</a>`:''}<button class="link-button" data-action="delete-item" data-id="${x.id}" data-trip="${t.id}">${icon('trash',12)} Remove</button></div></div></div>`).join('')}</div></div>`).join('')}`;
}
function tripPolls(t){return `<div class="section-head"><div><h2>Group polls</h2><p class="small-muted">Vote once per poll; update your vote until the poll closes.</p></div><button class="button small" data-action="create-poll" data-id="${t.id}">${icon('plus',13)} New poll</button></div>${!t.polls?.length?empty('No polls yet','Ask the group to choose dates, activities, a place to stay or any other shared decision.','create-poll','Create a poll','users'):t.polls.map(p=>{const totals=p.choices.map(c=>({c,n:Object.values(p.votes||{}).filter(v=>v.includes(c)).length}));const total=totals.reduce((a,x)=>a+x.n,0);const selected=p.votes?.[String(state.user.id)]||[];return `<div class="card card-pad" style="margin-bottom:13px"><div class="section-head"><h3 style="margin:0">${esc(p.question)}</h3>${p.closed?badge('closed'):`<span class="badge gold">${p.deadline?`Closes ${dateFmt(p.deadline)}`:'Open'}</span>`}</div><div class="small-muted">${total} vote${total===1?'':'s'} · ${p.multi_select?'choose all that apply':'choose one'}</div><form data-form="poll-vote"><input type="hidden" name="trip_id" value="${t.id}"><input type="hidden" name="poll_id" value="${p.id}">${totals.map(x=>`<label class="poll-option"><input type="${p.multi_select?'checkbox':'radio'}" name="${p.multi_select?'choices':'choice'}" value="${esc(x.c)}" ${selected.includes(x.c)?'checked':''} ${p.closed?'disabled':''}><strong>${esc(x.c)}</strong><span class="option-bar"><span style="width:${total?x.n/total*100:0}%"></span></span><span>${x.n}</span></label>`).join('')}${!p.closed?`<div class="form-actions" style="margin-top:10px"><button class="button secondary small" type="submit">Save vote</button></div>`:''}</form>${!p.closed&&p.created_by===state.user.id?`<button class="link-button" data-action="close-poll" data-trip="${t.id}" data-poll="${p.id}" style="margin-top:10px">Close poll</button>`:''}</div>`}).join('')}`;}
async function tripExpenses(t){let summary={balances:[],settlements:[]};try{summary=await api(`/trips/${t.id}/expenses/balances`)}catch{};const balances=summary.balances||[],settlements=summary.settlements||[];const members=t.members.filter(m=>m.user_id && m.workspace_access);const other=members.find(m=>m.user_id!==state.user.id);const memberOptions=(selectedId)=>members.map(m=>`<option value="${m.user_id}" ${m.user_id===selectedId?'selected':''}>${esc(m.name)}${m.user_id===state.user.id?' (you)':''}</option>`).join('');const settlementRows=settlements.length?settlements.map(s=>`<div class="notification-row"><span class="notice-icon">${icon('checkCircle',15)}</span><div style="flex:1"><h3>${esc(s.from_name)} → ${esc(s.to_name)} · ${money(s.amount)}</h3><p>${esc(s.note||'Recorded settlement')} · ${badge(s.status)}</p><time>${relativeTime(s.created_at)}</time></div>${s.status==='proposed'&&s.from_user_id===state.user.id?`<button class="button secondary tiny" data-action="settlement-decision" data-trip="${t.id}" data-id="${s.id}" data-decision="paid">Mark paid</button>`:''}${s.status==='paid'&&s.to_user_id===state.user.id?`<button class="button secondary tiny" data-action="settlement-decision" data-trip="${t.id}" data-id="${s.id}" data-decision="received">Confirm received</button>`:''}${['proposed','paid'].includes(s.status)&&[s.from_user_id,s.to_user_id].includes(state.user.id)?`<button class="link-button" data-action="settlement-decision" data-trip="${t.id}" data-id="${s.id}" data-decision="dismissed">Dismiss</button>`:''}</div>`).join(''):'<p class="small-muted">No settlement records yet.</p>';return `<div class="two-column"><div><div class="section-head"><div><h2>Shared costs</h2><p class="small-muted">Receipt amounts stay in local currency; balances and suggested settle-up are shown in INR using saved receipt rates. Dated reference rates are available, but bank and card rates may differ. TripSync does not move money.</p></div><button class="button small" data-action="add-expense" data-id="${t.id}">${icon('plus',13)} Add expense</button></div>${!t.expenses?.length?empty('No expenses recorded','Add a shared cost and choose how the group should split it.','add-expense','Add an expense','wallet'):`<div class="card">${t.expenses.map(e=>`<div class="notification-row"><span class="notice-icon">${icon('wallet',15)}</span><div style="flex:1"><h3>${esc(e.title)} ${e.settled?badge('settled'):''}</h3><p>${esc(e.category)} · paid by ${e.payer_id===state.user.id?'you':'a trip participant'} · split across ${e.participants?.length||0}</p><time>${relativeTime(e.created_at)}</time></div><strong style="font-size:13px">${money(e.amount,e.currency,2)}${e.currency!=='INR'?(e.conversion_state==='converted'?`<div class="small-muted">Approx. ${money(e.base_amount_inr,'INR')} at ${e.exchange_rate_to_inr} INR/${esc(e.currency)}</div>`:'<div class="small-muted" style="color:var(--red)">Needs FX review; excluded from balances</div>'):''}</strong>${!e.settled&&(e.payer_id===state.user.id||t.owner_id===state.user.id)?`<button class="button secondary tiny" data-action="settle-expense" data-trip="${t.id}" data-id="${e.id}">Mark settled</button>`:''}</div>`).join('')}</div>`}<div class="card card-pad" style="margin-top:14px"><div class="section-head"><div><h3 style="margin:0">Settlement records</h3><p class="small-muted">Record a payment arranged outside TripSync.</p></div></div>${settlementRows}<form data-form="settlement-create" style="margin-top:16px"><div class="form-grid"><div class="field"><label for="settlement-from">Paid by</label><select id="settlement-from" name="from_user_id" required>${memberOptions(state.user.id)}</select></div><div class="field"><label for="settlement-to">Paid to</label><select id="settlement-to" name="to_user_id" required>${memberOptions(other?.user_id)}</select></div><div class="field"><label for="settlement-amount">Amount · ₹</label><input id="settlement-amount" name="amount" type="number" min="0.01" step="0.01" required></div><div class="field"><label for="settlement-note">Note</label><input id="settlement-note" name="note" maxlength="300" placeholder="For example, fuel split"></div></div><div class="form-actions"><button class="button small" type="submit" ${other?'':'disabled'}>Record proposed payment</button></div></form></div></div><aside class="card card-pad"><div class="section-head"><h3 style="margin:0">Group balances</h3></div>${balances.length?balances.map(b=>`<div class="balance-row"><span>${esc(b.name)}</span><strong class="${b.net>0?'balance-positive':b.net<0?'balance-negative':''}">${b.net>0?'+':''}${money(b.net)}</strong></div>`).join(''):`<p class="small-muted">Balances will show after the first expense is added.</p>`}<div class="divider"></div><p class="small-muted">Positive means paid more than their share. Negative means their share is still due to the group. Balances and suggested transfers are in INR.</p>${summary.unconverted_expenses?.length?`<div class="callout red" style="margin-top:10px">${icon('shield',14)} ${summary.unconverted_expenses.length} legacy foreign-currency expense(s) lack a saved rate and are excluded from the INR balances. Review those receipts before settling.</div>`:''}${summary.suggested_settlements?.length?`<h4 style="margin:14px 0 7px">Suggested settle-up</h4>${summary.suggested_settlements.map(x=>`<div class="budget-row"><span>${esc(x.from_name)} pays ${esc(x.to_name)}</span><strong>${money(x.amount,'INR')}</strong></div>`).join('')}<p class="small-muted">Greedy netting suggestions; confirm with your group. They are not guaranteed globally minimal.</p>`:''}<div class="callout blue">${icon('shield',14)} Settle payments directly with your group. No money moves through TripSync.</div></aside></div>`;}

async function tripDiscussion(t){const comments=await api(`/trips/${t.id}/discussion`);return `<div class="two-column"><div class="card card-pad"><div class="section-head"><div><h2>Trip discussion</h2><p class="small-muted">A focused place for plan-specific questions and notes.</p></div></div>${comments.length?comments.map(c=>`<div class="review-row"><div class="review-heading"><strong>${esc(c.details?.author||'Trip member')}</strong><span class="small-muted">${relativeTime(c.created_at)}</span></div><p class="review-copy">${esc(c.details?.body||'')}</p></div>`).join(''):`<p class="small-muted">No discussion yet. Add a note to start.</p>`}<form data-form="trip-comment" style="margin-top:15px"><div class="field"><label for="discussion-note">Add a note</label><textarea id="discussion-note" name="body" required maxlength="2000" placeholder="Ask a planning question or share a useful detail…"></textarea><input type="hidden" name="trip_id" value="${t.id}"></div><div class="form-actions"><button class="button" type="submit">Post to trip ${icon('send',13)}</button></div></form></div><aside class="callout blue">${icon('users',14)} This is a trip discussion feed, not a full chat system. New comments notify the other participants.</aside></div>`;}

async function renderGroups(){const groups=await api('/groups');state.groupsData=groups;return `${pageHead('People you travel with','Your groups','Keep reusable circles of friends, family or colleagues. Group membership never confirms someone for a trip.','create-group','Create a group')}<div class="grid group-grid">${groups.length?groups.map(g=>`<article class="card group-card"><div class="section-head"><span class="group-symbol">${icon('users',18)}</span>${badge(g.category)}</div><h3 style="margin:13px 0 5px">${esc(g.name)}</h3><p class="small-muted">${esc(g.description||'A reusable group for shared trips.')}</p><div class="member-stack">${g.members.filter(m=>m.status==='active').slice(0,4).map((m,i)=>avatar(m.name,['green','blue','orange'][i%3])).join('')}${g.active_count>4?`<span class="more">+${g.active_count-4}</span>`:''}</div><div class="progress-row"><span>${g.active_count} active member${g.active_count===1?'':'s'}</span><span>${g.pending_count} invited</span></div><button class="button secondary small" data-action="open-group" data-id="${g.id}" style="width:100%;margin-top:13px">Open group ${icon('arrow',12)}</button></article>`).join(''):empty('Your travel circles start here','Create a group, add people by email and reuse that circle when you start a trip.','create-group','Create your first group','users')}</div><div class="callout blue" style="margin-top:17px">${icon('shield',15)} Contact selection is manual in this browser build. TripSync never uploads your address book.</div>`;}
async function renderGroupDetail(){if(!state.selectedGroup){go('groups');return '';}const g=await api(`/groups/${state.selectedGroup}`);state.groupData=g;const active=g.members.filter(m=>m.status==='active'),canManage=g.owner_id===state.user.id||g.members.some(m=>m.user_id===state.user.id&&m.role==='admin');return `<button class="link-button" data-page="groups" style="margin-bottom:15px">${icon('back',13)} All groups</button>${pageHead(g.category,g.name,g.description||`${active.length} active members · ${g.trips.length} shared trip plans`,'create-trip','Plan a trip from this group')}<div class="two-column"><div class="grid"><div class="card card-pad"><div class="section-head"><div><h2>Members</h2><p class="small-muted">${active.length} active · ${g.pending_count||0} invitations pending</p></div>${canManage?`<button class="button small" data-action="invite-group" data-id="${g.id}">${icon('plus',13)} Invite contact</button>`:''}</div>${g.members.map((m,i)=>`<div class="member-line"><div class="member-person">${avatar(m.name,['green','blue','orange'][i%3])}<div><div class="member-name">${esc(m.name)} ${m.user_id===g.owner_id?'<span class="small-muted">· creator</span>':''}</div><div class="member-email">${esc(m.email)}</div></div></div><div style="display:flex;align-items:center;gap:6px">${badge(m.status)}${m.status==='active'?badge(m.role):''}${canManage&&m.user_id!==g.owner_id&&m.status==='active'?`<button class="button secondary tiny" data-action="member-role" data-id="${m.id}" data-group="${g.id}" data-role="${m.role==='admin'?'member':'admin'}">${m.role==='admin'?'Remove admin':'Make admin'}</button>`:''}${canManage&&m.user_id!==g.owner_id?`<button class="icon-button" data-action="remove-member" data-id="${m.id}" data-group="${g.id}" title="Remove member">${icon('trash',13)}</button>`:''}</div></div>`).join('')}</div><div class="card card-pad"><div class="section-head"><h2>Shared trip plans</h2><button class="link-button" data-action="create-trip-from-group" data-id="${g.id}">New plan ${icon('arrow',12)}</button></div>${g.trips.length?`<div class="trip-list">${g.trips.map(t=>tripRow(t)).join('')}</div>`:`<p class="small-muted">No trips from this group yet. When you create a trip here, active members become suggested invitees, not confirmed participants.</p>`}</div></div><aside class="card card-pad"><div class="eyebrow">Group activity</div><h3 style="margin:8px 0 15px">A light touch, not another group chat</h3>${g.activity?.length?g.activity.map(a=>`<div class="timeline-row"><div class="timeline-time">${relativeTime(a.created_at)}</div><div><div class="timeline-title">${esc(a.action.replaceAll('.',' '))}</div><div class="timeline-meta">${esc(JSON.stringify(a.details||{}))}</div></div></div>`).join(''):`<p class="small-muted">Invitations, updates and trip decisions will appear here.</p>`}<div class="divider"></div><p class="small-muted">For now, TripSync keeps planning activity and polls together. Full group chat is intentionally not enabled.</p></aside></div>`;}

async function renderDiscover(){const q=state.destinationQuery||'';let places=await api(`/destinations?q=${encodeURIComponent(q)}&category=${encodeURIComponent(state.destinationFilter)}`);state.destinationResults=places;const categories=['All','Hill station','Beach','Nature','Heritage','Adventure','Waterfront'];return `${pageHead('Go somewhere worth sharing','Find your next place','Explore destinations with community notes, season guidance and an honest planning estimate.','', '')}<div class="toolbar"><div class="search-field">${icon('search',15)}<input id="destination-search" value="${esc(q)}" placeholder="Search places or states" aria-label="Search destinations"></div><select id="destination-category" aria-label="Destination category">${categories.map(c=>`<option ${c===state.destinationFilter?'selected':''}>${c}</option>`).join('')}</select></div><div class="callout blue" style="margin-bottom:16px">${icon('spark',15)} Destination summaries and budget ranges are local sample content. Maps, weather and live travel rates are not connected.</div><div class="destination-grid">${places.map(p=>destinationCard(p)).join('')||empty('No places in this search','Try a broader destination or category.','','','map')}</div>`;}
function destinationCard(p){return `<article class="destination-card">${cardImage(p.image,p.name)}<div class="place-body"><div class="place-meta"><span>${icon('pin',12)} ${esc(p.state)}</span><span>${p.rating?`${icon('star',12)} ${p.rating} · ${p.reviews_count} reviews`:'New · community rating not yet available'}</span></div><h3 class="place-name">${esc(p.name)}</h3><p class="place-desc">${esc(p.description)}</p><div class="tag-row">${(p.tags||[]).slice(0,3).map(x=>`<span class="tag">${esc(x)}</span>`).join('')}</div><div class="place-footer"><span class="small-muted">${esc(p.best_season)}</span><button class="link-button" data-action="open-destination" data-id="${esc(p.slug)}">Explore ${icon('arrow',12)}</button></div></div></article>`;}
async function renderDestinationDetail(){if(!state.selectedDestination){go('discover');return '';}const p=await api(`/destinations/${encodeURIComponent(state.selectedDestination)}`);state.destinationData=p;const maps=`https://www.openstreetmap.org/search?query=${encodeURIComponent(`${p.name}, ${p.state}, India}`)}`;return `<button class="link-button" data-page="discover" style="margin-bottom:15px">${icon('back',13)} Destinations</button><div class="detail-layout"><div><div class="detail-image">${imageUrl(p.image)?`<img src="${imageUrl(p.image)}" alt="${esc(p.name)}">`:''}</div><div class="card card-pad" style="margin-top:14px"><div class="section-head"><div><div class="eyebrow">${esc(p.category)} · ${esc(p.state)}</div><h2 style="margin:6px 0">Community notes</h2></div><div><button class="button secondary small" data-action="add-review" data-id="${p.slug}">Write a review</button><button class="link-button" data-action="report" data-entity="destination" data-id="${p.id}" style="margin-left:10px">Report place</button></div></div>${p.reviews?.length?p.reviews.map(r=>`<div class="review-row"><div class="review-heading"><strong>${esc(r.title||'A trip report')}</strong><span><span class="star">${icon('star',12)}</span> ${r.rating}/5 ${r.verified_visit?`<span class="badge">Visited</span>`:''}</span></div><div class="small-muted" style="margin-top:4px">${esc(r.author)} · ${relativeTime(r.created_at)}</div><p class="review-copy">${esc(r.body)}</p></div>`).join(''):`<p class="small-muted">No approved community reviews yet. Share a thoughtful note after your visit.</p>`}</div></div><aside class="grid"><div class="card card-pad"><div class="eyebrow">A feel for the place</div><h1 style="font-size:27px;margin:7px 0">${esc(p.name)}</h1><p class="page-subtitle">${esc(p.description)}</p><div class="divider"></div><div class="budget-row"><span>Best time to visit</span><strong>${esc(p.best_season)}</strong></div><div class="budget-row"><span>Indicative planning range</span><strong>${esc(p.budget_range)}</strong></div><div class="budget-row"><span>Community confidence</span><strong>${p.rating?`${p.rating}/5 · ${p.reviews.length} reviews`:'Early sample'}</strong></div><div class="tag-row">${(p.tags||[]).map(x=>`<span class="tag">${esc(x)}</span>`).join('')}</div><a class="button secondary small" style="width:100%;margin-top:10px" href="${maps}" target="_blank" rel="noopener noreferrer">${icon('pin',13)} Search map provider</a><button class="button small" data-action="save-destination" data-id="${esc(p.slug)}" style="width:100%;margin-top:8px">${icon('heart',13)} Add to a trip</button><p class="small-muted" style="margin:10px 0 0">Map opens OpenStreetMap search. TripSync does not track your location.</p></div><div class="callout blue">${icon('shield',14)} Review content is moderated. A visit badge reflects what a reviewer reported; TripSync does not continuously track location.</div></aside></div>`;}

async function renderStays(){const f=state.stayFilter;const params=new URLSearchParams();for(const [k,v]of Object.entries(f))if(v)params.set(k,v);let props=await api(`/properties?${params}`);state.propertyResults=props;return `${pageHead('A good place to land','Stays for the group','Compare published partner listings. Contact a property directly to ask about your dates and final rates.','','')}<form class="toolbar" id="stay-search" data-form="stay-search"><div class="search-field">${icon('search',15)}<input name="destination" value="${esc(f.destination||'')}" placeholder="Destination" aria-label="Search stays by destination"></div><select name="property_type"><option value="">Every property type</option>${['Hotel','Resort','Villa','Homestay','Guest house','Hostel','Apartment','Eco-stay'].map(x=>`<option ${f.property_type===x?'selected':''}>${x}</option>`).join('')}</select><input name="max_price" type="number" min="0" value="${esc(f.max_price||'')}" placeholder="Max ₹ / night" aria-label="Maximum nightly price"><input name="guests" type="number" min="1" max="100" value="${esc(f.guests||'')}" placeholder="Guests" aria-label="Guest count"><label class="checkline" style="white-space:nowrap"><input type="checkbox" name="private_pool" ${f.private_pool?'checked':''}> Private pool</label><button class="button small" type="submit">Search ${icon('search',13)}</button></form><div class="callout blue" style="margin-bottom:16px">${icon('shield',15)} These are sample catalogue listings. No date-specific availability or live quote is supplied. A contact click is an enquiry, not a booking.</div><div class="property-grid">${props.map(propertyCard).join('')||empty('No listings match yet','Clear one of the filters or try another destination.','','','bed')}</div>`;}
function propertyCard(p){return `<article class="property-card">${cardImage(p.image,p.name)}<div class="place-body"><div class="place-meta"><span>${esc(p.property_type)} · ${esc(p.destination)}</span>${p.partner_verified?`<span class="badge">${icon('shield',10)} Partner verified</span>`:''}</div><h3 class="place-name" style="font-size:15px">${esc(p.name)}</h3><p class="place-desc">${esc(p.description)}</p><div class="tag-row">${(p.amenities||[]).slice(0,4).map(a=>`<span class="tag">${esc(a)}</span>`).join('')}</div><div class="place-footer"><span><strong>${money(p.price_from)}</strong><span class="small-muted"> / starting night</span></span><button class="link-button" data-action="open-property" data-id="${p.id}">Details ${icon('arrow',12)}</button></div>${p.offers?.length?`<p class="small-muted" style="margin:10px 0 0"><span class="badge orange">${esc(p.offers[0].title)}</span></p>`:''}</div></article>`;}
async function renderPropertyDetail(){if(!state.selectedProperty){go('stays');return '';}const p=await api(`/properties/${state.selectedProperty}`);state.propertyData=p;return `<button class="link-button" data-page="stays" style="margin-bottom:15px">${icon('back',13)} Stay search</button><div class="detail-layout"><div><div class="detail-image">${imageUrl(p.image)?`<img src="${imageUrl(p.image)}" alt="${esc(p.name)}">`:''}</div><div class="card card-pad" style="margin-top:14px"><div class="eyebrow">Partner description</div><h2 style="margin:7px 0 9px">About this stay</h2><p class="page-subtitle">${esc(p.description)}</p><div class="tag-row" style="margin-top:14px">${(p.amenities||[]).map(a=>`<span class="tag">${esc(a)}</span>`).join('')}</div><div class="divider"></div><div class="callout blue">${icon('shield',14)} Sample catalogue listing. Confirm exact dates, occupancy, cancellation terms and final price directly with the property.</div></div></div><aside class="grid"><div class="card card-pad"><div class="place-meta">${esc(p.property_type)} · ${esc(p.destination)}${p.partner_verified?` · ${icon('shield',11)} Verified partner`:''}</div><h1 style="font-size:25px;margin:9px 0">${esc(p.name)}</h1><div class="estimate-big">${money(p.price_from)}<span class="small-muted"> / starting night</span></div><div class="budget-row"><span>Maximum capacity</span><strong>${p.capacity} guests</strong></div><div class="budget-row"><span>Rooms listed</span><strong>${p.rooms}</strong></div><div class="budget-row"><span>Private pool</span><strong>${p.private_pool?'Yes':'No'}</strong></div>${p.offers?.map(o=>`<div class="decision-card"><span class="stat-icon orange">${icon('spark',14)}</span><div><strong>${esc(o.title)}</strong><p>${esc(o.terms||'Check full terms directly with the property.')} · until ${dateFmt(o.valid_until)}</p></div></div>`).join('')||''}<div class="divider"></div><div class="grid" style="grid-template-columns:1fr 1fr"><button class="button small" data-action="contact-property" data-id="${p.id}" data-channel="phone">${icon('phone',13)} Call</button>${p.whatsapp?`<button class="button secondary small" data-action="contact-property" data-id="${p.id}" data-channel="whatsapp">WhatsApp</button>`:''}${p.booking_url?`<button class="button secondary small" style="grid-column:1/-1" data-action="contact-property" data-id="${p.id}" data-channel="website">Visit official website ${icon('arrow',12)}</button>`:''}</div><p class="small-muted" style="margin:12px 0 0">Enquiry only · TripSync does not process bookings or payments.</p></div><button class="button secondary" data-action="save-property" data-id="${p.id}">${icon('heart',14)} Add to a trip shortlist</button></aside></div>`;}

function renderConcierge() {
  const mfe = window.TripSyncPlacesMFE;
  const result = state.aiLastResult;
  const pipelineHtml = result && mfe && window.TripSyncMFE
    ? window.TripSyncMFE.renderWithBoundary('places-ai-mfe', () => mfe.renderPipeline(result), state)
    : '';
  const lookingForStays = result?.requirements?.focus === 'stays';
  const prompts = [
    ['Private pool · Munnar', 'Find a private pool villa in Munnar for 6 people under ₹8,000 per night'],
    ['3 days · Tea and hiking', 'Suggest a three-day trip in January for two people interested in tea and hiking'],
    ['Coorg · 4 friends', 'Recommend nature and coffee places in Coorg for 4 friends in November'],
  ];
  return `${pageHead('Trip planner',AI_PLANNER_TITLE,'Find places your group will love and turn those ideas into a day-by-day plan.')}
    <div class="two-column ai-workspace">
      <div>
        <section class="card card-pad">
          <div class="section-head"><h2>Tell us about your trip</h2><span class="stat-icon blue">${icon('spark',18)}</span></div>
          <div class="chat-area" id="chat-area">${state.aiTurns.length
            ? state.aiTurns.map(t=>`<div class="chat-bubble ${t.role==='user'?'user':''}">${esc(t.text)}</div>`).join('')
            : '<div class="chat-bubble">Where are you thinking of going? Share your group size, trip length, budget and interests so we can find ideas that fit.</div>'}
          </div>
          <div class="prompt-chips">${prompts.map(([label,prompt])=>`<button type="button" class="button secondary small" data-action="prompt" data-prompt="${esc(prompt)}">${esc(label)}</button>`).join('')}</div>
          <form class="chat-form" data-form="concierge">
            <textarea name="message" id="ai-message" required maxlength="1500" placeholder="Describe the trip you have in mind…" aria-label="Describe your trip" aria-describedby="ai-helper"></textarea>
            <button type="submit" class="button">Send ${icon('send',15)}</button>
          </form>
          <p class="small-muted ai-helper" id="ai-helper">Avoid sensitive details. TripSync saves your messages. Enter sends; Shift+Enter adds a line.</p>
        </section>
        ${result && mfe ? mfe.renderDayPlan(result) : ''}
      </div>
      <aside>
        <section class="card card-pad">
          <div class="eyebrow">Matched to your group</div>
          <h2>${lookingForStays ? 'Matching stays' : 'Recommended places'}</h2>
          ${result?.scoring_provider ? `<p class="small-muted"><strong>Ranked by ${esc(result.scoring_provider)}.</strong> Scores compare fit, not ratings or availability.</p>` : ''}
          <div id="ai-results">${state.aiResults?.length
            ? aiResultCards(state.aiResults)
            : `<p class="small-muted">${result ? 'No matching catalogue records for this request.' : 'Send a trip idea to see suggestions, why they fit, and where the information came from.'}</p>`}
          </div>
        </section>
        ${lookingForStays && mfe ? mfe.renderCuratedPlaces(result) : ''}
        <details class="card card-pad ai-notes">
          <summary>Privacy and place sources</summary>
          <p>Skip sensitive personal details. TripSync saves your runs. If an external AI provider is configured, it receives your current prompt, trip constraints, and place facts, without your account details or earlier chat turns. Without one, TripSync uses saved places and local scoring. Confirm business hours, prices and availability before travelling.</p>
          ${state.aiProvider ? `<p>Last response: ${esc(state.aiProvider)}</p>` : ''}
          <p>Place data: <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">© OpenStreetMap contributors (ODbL)</a> · <a href="https://opentripmap.io/" target="_blank" rel="noopener noreferrer">OpenTripMap</a>.</p>
        </details>
      </aside>
    </div>
    ${pipelineHtml ? `<details class="ai-notes"><summary>How these picks were made</summary>${pipelineHtml}</details>` : ''}`;
}
function aiResultCards(results) {
  const mfe = window.TripSyncPlacesMFE;
  return results.map(p => {
    const kind = p.recommendation_type || (p.slug ? 'destination' : 'property');
    const id = p.slug || p.id;
    const region = p.destination || p.state;
    const canSave = ['attraction','destination','property'].includes(kind);
    return `<article class="result-card">
      <h4>${esc(p.name)}${region && region !== p.name ? ` &middot; ${esc(region)}` : ''}</h4>
      ${mfe?.renderScoreBadge(p) || (!Number.isFinite(p.match_score) ? '<p class="small-muted">Not enough evidence to score</p>' : '')}
      <p>${(p.match_reasons || []).map(esc).join(' &middot; ')}</p>
      ${p.season_advisory ? `<div class="small-muted">${esc(p.season_advisory)}</div>` : ''}
      ${p.description ? `<div class="small-muted">${esc(p.description)}</div>` : ''}
      ${p.estimate ? `<div class="small-muted" style="margin-top:7px">Indicative ${esc(p.estimate.days)}-day sample range: ${money(p.estimate.per_person.low)}&ndash;${money(p.estimate.per_person.high)} / person</div>` : ''}
      ${p.source ? `<div class="small-muted" style="margin-top:7px">Source: ${esc(p.source)}${p.source_url?.startsWith('https://') ? ` &middot; <a href="${esc(p.source_url)}" target="_blank" rel="noopener noreferrer">Open source</a>` : ''}</div>` : ''}
      ${canSave ? `<button class="link-button" data-action="save-ai-result" data-id="${esc(id)}" data-type="${esc(kind)}" style="margin-top:8px">${icon('heart',12)} Save to a trip</button>` : ''}
    </article>`;
  }).join('');
}
async function renderObservability(){const [obs,eventsData,nosqlData,manifest]=await Promise.all([api('/system/observability'),api('/system/events?limit=15'),api('/system/nosql'),window.TripSyncMFE?window.TripSyncMFE.loadManifest():Promise.resolve({remotes:[]})]);const remotes=window.TripSyncMFE?window.TripSyncMFE.listRemotes():[];const body=window.TripSyncMFE?window.TripSyncMFE.renderWithBoundary('ops-observability-mfe',null,{obs,eventsData,nosqlData,manifest,remotes,icon}):'<div class="callout red">Observability MFE not loaded.</div>';return `${pageHead('Platform Architecture & SRE MFE','System, Cache, NoSQL & CDC Stream','Inspect live cache hit rates, polyglot SQL+NoSQL documents, real-time CDC/Kafka outbox events, GraphQL BFF, and alerting rules.','','')}${body}`;}

function renderBudget(){return `${pageHead('Know the shape of the spend','Budget intelligence','Plan a range before the group commits. Replace the sample starting values with quotes you have received.','','')}<div class="two-column"><form class="card card-pad" data-form="budget"><div class="eyebrow">Trip inputs</div><h2 style="margin:7px 0 17px">Estimate a shared budget</h2><div class="form-grid"><div class="field"><label>Destination</label><select name="destination">${['Munnar','South Goa','Coorg','Jaipur','Meghalaya','Alappuzha'].map(x=>`<option>${x}</option>`).join('')}</select></div><div class="field"><label>Travel month</label><select name="month">${['January','February','March','April','May','June','July','August','September','October','November','December'].map(x=>`<option>${x}</option>`).join('')}</select></div><div class="field"><label>Trip length (days)</label><input type="number" name="days" min="1" max="30" value="3" required></div><div class="field"><label>Group size</label><input type="number" name="group_size" min="1" max="100" value="4" required></div><div class="field"><label>Travel style</label><select name="transport_mode"><option value="mixed">Mixed or not sure</option><option value="road">Road</option><option value="train">Train</option><option value="flight">Flight</option></select></div><div class="field"><label>Transport per person · ₹</label><input type="number" name="transport_per_person" min="0" placeholder="Use sample starting value"></div><div class="field"><label>Stay per night for group · ₹</label><input type="number" name="stay_per_night_group" min="0" placeholder="Use sample starting value"></div><div class="field"><label>Food per person per day · ₹</label><input type="number" name="food_per_person_day" min="0" placeholder="Use sample starting value"></div><div class="field full"><label>Activities per person per day · ₹</label><input type="number" name="activities_per_person_day" min="0" placeholder="Use sample starting value"></div></div><div class="form-actions"><button type="submit" class="button">Calculate range ${icon('arrow',13)}</button></div></form><aside class="grid"><div class="card card-pad" id="budget-output">${state.budgetResult?budgetOutput(state.budgetResult):`<div class="eyebrow">Planning range</div><h2 style="margin:7px 0 13px">Your estimate will appear here</h2><p class="small-muted">The range includes transport, shared accommodation, food and activities. It is not a quote or a prediction of current market prices.</p>`}</div><div class="card card-pad"><div class="section-head"><div><div class="eyebrow">Destination comparison</div><h3 style="margin:7px 0 0">Same trip, different place</h3></div></div><form data-form="compare" class="grid"><div class="field"><label>Destinations (choose 2–5)</label><select name="destinations" multiple size="5">${['Munnar','South Goa','Coorg','Jaipur','Meghalaya','Alappuzha'].map(x=>`<option>${x}</option>`).join('')}</select><small>Use Ctrl or Command to select several.</small></div><div class="form-grid"><div class="field"><label>Days</label><input name="days" type="number" min="1" max="30" value="3"></div><div class="field"><label>People</label><input name="group_size" type="number" min="1" max="100" value="4"></div></div><div class="field"><label>Month</label><select name="month">${['January','February','March','April','May','June','July','August','September','October','November','December'].map(x=>`<option>${x}</option>`).join('')}</select></div><button class="button secondary small" type="submit">Compare ranges ${icon('arrow',12)}</button></form><div id="compare-output" style="margin-top:12px">${state.compareResult?compareOutput(state.compareResult):''}</div></div></aside></div><div class="callout blue" style="margin-top:16px">${icon('shield',15)} The starting references are illustrative local sample values, adjusted by a coarse seasonal index. No live fares, hotel quotes, or weather are connected to these budget estimates.</div>`;}
function budgetOutput(r){return `<div class="eyebrow">${esc(r.destination)} · ${esc(r.month)} · ${r.days} days · ${r.group_size} people</div><div class="estimate-big">${money(r.per_person.likely)}<span class="small-muted"> / person</span></div><div class="range-bar"><span style="left:50%"></span></div><div class="place-meta"><span>Lower estimate ${money(r.per_person.low)}</span><span>Upper estimate ${money(r.per_person.high)}</span></div><div class="divider"></div>${Object.entries(r.breakdown).map(([k,v])=>`<div class="budget-row"><span>${esc(k[0].toUpperCase()+k.slice(1))}</span><strong>${money(v.likely)} / person</strong></div>`).join('')}<div class="divider"></div><div class="budget-row"><strong>Likely group total</strong><strong>${money(r.group_total.likely)}</strong></div><p class="small-muted" style="margin:12px 0 0">${esc(r.source)}</p>`;}
function compareOutput(result){return result.results.map(r=>`<div class="budget-row"><span>${esc(r.destination)}</span><strong>${money(r.per_person.low)}–${money(r.per_person.high)} / person</strong></div>`).join('')+`<p class="small-muted" style="margin-top:8px">${esc(result.note)}</p>`;}

async function renderDocuments(){
  const [docs,trips]=await Promise.all([api('/documents'),api('/trips')]);
  const offlineRows=await window.TripSyncOffline?.list().catch(()=>[])||[];
  const offlineIds=new Set(offlineRows.map(row=>String(row.id)));
  const rows=docs.map(d=>`<tr><td><div class="table-primary">${icon('file',13)} ${esc(d.filename)}</div><div class="small-muted">${esc(d.media_type)}</div></td><td>${(d.size/1024).toFixed(0)} KB</td><td>${d.shared_with_trip?`Shared with ${esc(d.trip_name||'Trip')}`:'Private to you'}</td><td>${dateFmt(d.created_at)}</td><td class="table-actions"><button class="button secondary tiny" data-action="${offlineIds.has(String(d.id))?'open-offline':'save-offline'}" data-id="${d.id}" data-filename="${esc(d.filename)}">${offlineIds.has(String(d.id))?'Open offline':'Save encrypted offline'}</button><button class="button secondary tiny" data-action="download-doc" data-id="${d.id}" data-filename="${esc(d.filename)}">Download</button>${d.can_delete?`<button class="button danger-soft tiny" data-action="delete-doc" data-id="${d.id}">Delete</button>`:''}</td></tr>`).join('');
  return `${pageHead('Keep the essentials together','Trip document vault','Keep private files in your account or deliberately share tickets and vouchers with accepted members of a trip.','','')}<div class="two-column"><div class="card card-pad"><div class="section-head"><h2>Documents you can access</h2><span class="badge gray">Private + shared trips</span></div>${docs.length?`<div class="table-wrap"><table><thead><tr><th>File</th><th>Size</th><th>Access</th><th>Added</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`:empty('No documents stored','Upload a private file or attach a document to a trip so its participating members can access it.','','','file')}<p class="small-muted" style="margin-top:12px"><a class="link-button" href="/offline.html">Open offline vault on this device</a></p></div><aside class="card card-pad"><div class="eyebrow">Safe sharing</div><h3 style="margin:7px 0 15px">Add a document</h3><form data-form="document" class="grid"><div class="field"><label>Choose a file</label><input name="file" type="file" accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/jpeg,image/png,image/webp" required><small>PDF, JPEG, PNG or WebP - up to 10 MB. File signature is checked.</small></div><div class="field"><label>Attach to a trip (optional)</label><select name="trip_id"><option value="">Personal - only you can access</option>${trips.map(t=>`<option value="${t.id}">${esc(t.name)}${t.destination?`, ${esc(t.destination)}`:''}</option>`).join('')}</select></div><label class="checkline"><input type="checkbox" name="confirm_shared"> If I choose a trip, I understand its participating members can view and download this copy.</label><button class="button" type="submit">${icon('upload',14)} Upload safely</button></form><div class="divider"></div><div class="callout blue">Trip sharing is limited to the organiser and members who accepted or marked themselves interested/maybe. Each member must save their own encrypted offline copy. The uploader controls server deletion, but downloaded copies cannot be recalled. Server copies are encrypted at rest and device-offline copies use your passphrase, but ClamAV and private object storage depend on server configuration; use synthetic files in the demo.</div></aside></div>`;
}
async function renderNotifications(){const items=await api('/notifications');return `${pageHead('Stay in the loop','Notifications','Updates for group invitations, trip responses and moderation actions. Notifications refresh in this browser every 45 seconds.','read-all','Mark all read')}<div class="card">${items.length?items.map(n=>`<article class="notification-row ${n.read?'':'unread'}"><span class="notice-icon">${icon(n.kind==='trip'?'plane':n.kind==='group'?'users':n.kind==='partner'?'building':'bell',15)}</span><div style="flex:1"><h3>${esc(n.title)}</h3><p>${esc(n.body)}</p><time>${relativeTime(n.created_at)}</time></div>${n.read?'<span class="badge gray">Read</span>':`<button class="button secondary tiny" data-action="mark-read" data-id="${n.id}">Mark read</button>`}</article>`).join(''):`<div style="padding:25px">${empty('Nothing new right now','When a group member responds, an invitation arrives or a listing is moderated, it will show here.','','','bell')}</div>`}</div>`;}

async function renderInvite(){try{const isTrip=state.inviteType==='trip';const invite=await api(`${isTrip?'/trips':'/groups'}/invitations/${encodeURIComponent(state.inviteToken)}`);return `${pageHead('A friend made a plan',isTrip?'You’re invited to a trip':'You’re invited to a group',`Expires ${dateFmt(invite.expires_at,{month:'short',day:'numeric',year:'numeric'})}`,'','')}<div class="card card-pad" style="max-width:560px"><div class="group-symbol">${icon(isTrip?'plane':'users',20)}</div><h2 style="margin:14px 0 7px">${esc(isTrip?invite.trip:invite.group)}</h2>${isTrip&&invite.destination?`<p class="small-muted">${esc(invite.destination)}</p>`:''}<p class="page-subtitle">${isTrip?'Respond to this trip separately from any travel group membership.':'Accept to join this reusable travel group. You will still be invited separately to each trip plan.'}</p><div class="form-actions" style="justify-content:flex-start">${isTrip?`<button class="button" data-action="respond-invite" data-value="interested">I’m interested ${icon('check',13)}</button><button class="button secondary" data-action="respond-invite" data-value="maybe">Maybe</button><button class="button danger-soft" data-action="respond-invite" data-value="not_interested">Can’t make it</button>`:`<button class="button" data-action="respond-invite" data-value="accept">Accept group invite ${icon('check',13)}</button><button class="button danger-soft" data-action="respond-invite" data-value="decline">Decline</button>`}</div></div>`;}catch(err){return `${pageHead('Invitation link','This invitation cannot be opened',err.message,'','')}<button class="button secondary" data-page="groups">View your groups</button>`;}}

function renderSettings(){const prefs=state.user.preferences||{};return `${pageHead('Your account','Profile & settings','Update the name and preferences used to personalise your group travel planning.','','')}<div class="two-column"><form class="card card-pad" data-form="profile"><div class="eyebrow">Traveller profile</div><h2 style="margin:7px 0 17px">A little about you</h2><div class="form-grid"><div class="field full"><label>Full name</label><input name="name" required maxlength="100" value="${esc(state.user.name)}"></div><div class="field full"><label>Email</label><input value="${esc(state.user.email)}" disabled><small>Email changes and email verification require a connected delivery provider.</small></div><div class="field"><label>Usual budget range</label><select name="budget"><option ${prefs.budget==='Under ₹10,000'?'selected':''}>Under ₹10,000</option><option ${prefs.budget==='₹10k–₹15k'?'selected':''}>₹10k–₹15k</option><option ${prefs.budget==='₹15k–₹25k'?'selected':''}>₹15k–₹25k</option><option ${prefs.budget==='₹25k+'?'selected':''}>₹25k+</option></select></div><div class="field"><label>Travel style</label><select name="style"><option ${prefs.style==='Slow and scenic'?'selected':''}>Slow and scenic</option><option ${prefs.style==='Active and outdoors'?'selected':''}>Active and outdoors</option><option ${prefs.style==='Food and culture'?'selected':''}>Food and culture</option><option ${prefs.style==='A bit of everything'?'selected':''}>A bit of everything</option></select></div><div class="field full"><label>Interests</label><div class="tag-row">${['Nature','Food','Culture','Adventure','Beach','History','Wellness'].map(x=>`<label class="tag"><input type="checkbox" name="interest" value="${x}" ${(prefs.interests||[]).includes(x)?'checked':''}> ${x}</label>`).join('')}</div></div><div class="field"><label>Preferred accommodation</label><select name="accommodation">${['Any','Homestay','Hotel','Villa','Hostel','Resort'].map(x=>`<option ${prefs.accommodation===x?'selected':''}>${x}</option>`).join('')}</select></div><div class="field"><label>Food preferences</label><input name="food" value="${esc(prefs.food||'')}" placeholder="Optional"></div></div><div class="form-actions"><button class="button" type="submit">Save preferences ${icon('check',13)}</button></div></form><aside class="grid"><div class="card card-pad"><div class="eyebrow">Account</div><h3 style="margin:7px 0 12px">Session and privacy</h3><div class="budget-row"><span>Account role</span><strong>${esc(roleTitle(state.user.role))}</strong></div><div class="budget-row"><span>Email verified</span><strong>${state.user.email_verified?'Yes':'Needs verification'}</strong></div><div class="budget-row"><span>Signed in as</span><strong>${esc(state.user.email)}</strong></div><button class="button secondary small" data-action="signout" style="margin-top:13px">${icon('logout',13)} Sign out</button></div><div class="callout blue">${icon('shield',15)} Contact permission is never requested on the web. Add invitees one at a time. Deleting a profile and all related data needs the production account-management workflow.</div><div class="card card-pad"><h3>About this workspace</h3><p class="small-muted">The browser build uses a local database and sample catalogue. See the deployment guide for configured providers, data ownership and the ten hackathon criteria.</p><button class="link-button" data-page="about">Read architecture notes ${icon('arrow',12)}</button></div></aside></div>`;}

async function renderPartner(){
  let pendingProfile=null;try{pendingProfile=await api('/partners/me')}catch{}
  if(state.user.role!=='partner'){
    if(pendingProfile)return `${pageHead('Partner application',pendingProfile.business_name,'Your application is in the moderation queue. The partner role and listing tools become available after an administrator approves the business.','','')}<div class="callout blue">${icon('clock',15)} Application status: ${esc(pendingProfile.status)}.</div>`;
    return `${pageHead('Grow with TripSync','Partner registration','Apply to publish a listing. A TripSync admin reviews partner profiles and individual properties.','','')}<div class="two-column"><form class="card card-pad" data-form="partner-register"><div class="eyebrow">Business application</div><h2 style="margin:7px 0 17px">Tell us about the business</h2><div class="form-grid"><div class="field"><label>Business name</label><input name="business_name" required maxlength="160"></div><div class="field"><label>Representative</label><input name="representative" required maxlength="100" value="${esc(state.user.name)}"></div><div class="field"><label>Phone</label><input name="phone" type="tel" required maxlength="30"></div><div class="field"><label>Property type</label><select name="business_type">${['Hotel','Resort','Villa','Homestay','Guest house','Hostel','Service apartment','Eco-stay'].map(x=>`<option>${x}</option>`).join('')}</select></div><div class="field full"><label>Business address</label><input name="address" required maxlength="300"></div><div class="field full"><label>Verification notes</label><textarea name="notes" placeholder="Business registration or owner verification details; secure document upload is not connected in this build."></textarea></div></div><div class="form-actions"><button class="button" type="submit">Submit for review ${icon('arrow',13)}</button></div></form><aside class="grid"><div class="callout blue">${icon('shield',15)} Applications and new listings require independent TripSync admin review. A partner cannot approve their own property or edit community ratings.</div><div class="card card-pad"><h3>Review process</h3><div class="timeline-list"><div class="timeline-row"><div class="timeline-time">01</div><div><div class="timeline-title">Business profile</div><div class="timeline-meta">Application goes to the admin queue.</div></div></div><div class="timeline-row"><div class="timeline-time">02</div><div><div class="timeline-title">Property submission</div><div class="timeline-meta">Every property is reviewed before public display.</div></div></div><div class="timeline-row"><div class="timeline-time">03</div><div><div class="timeline-title">Partner contact</div><div class="timeline-meta">Guests ask you directly; TripSync does not confirm a booking.</div></div></div></div></div></aside></div>`;
  }
  let p=pendingProfile;if(!p)return `${pageHead('Partner setup','Partner profile not found','Sign out and register a partner account before using the listing portal.','','')}`;
  const tab=state.partnerTab;
  return `${pageHead('Property partner portal',p.business_name,'Manage listing information, offers and direct enquiry channels. Clicks measure interest, not bookings.','new-property','Add a property')}<div class="stats-grid">${stat('building','Your listings',p.properties.length,'Across all review states','blue')}${stat('checkCircle','Published',p.properties.filter(x=>x.status==='approved').length,'Visible in public search','')}${stat('clock','In review',p.properties.filter(x=>x.status==='pending').length,'Admin approval required','yellow')}${stat('arrow','Contact clicks',p.properties.reduce((n,x)=>n+(x.engagement_clicks||0),0),'Not confirmed bookings','orange')}</div><div class="tab-row">${[['overview','Properties'],['offers','Offers'],['analytics','Analytics'],['business','Business profile']].map(([k,v])=>`<button class="tab-button ${tab===k?'active':''}" data-action="partner-tab" data-tab="${k}">${v}</button>`).join('')}</div>${tab==='overview'?partnerProperties(p):tab==='offers'?partnerOffers(p):tab==='analytics'?await partnerAnalytics():partnerBusiness(p)}`;
}
function partnerProperties(p){return `<div class="table-wrap"><table><thead><tr><th>Property</th><th>Status</th><th>Start rate</th><th>Contacts</th><th></th></tr></thead><tbody>${p.properties.map(x=>`<tr><td><div class="table-primary">${esc(x.name)}</div><div class="small-muted">${esc(x.destination)} · ${esc(x.property_type)}</div></td><td>${badge(x.status)}</td><td>${money(x.price_from)} / night</td><td>${x.engagement_clicks||0}</td><td class="table-actions"><button class="button secondary tiny" data-action="partner-edit-property" data-id="${x.id}">Edit</button><button class="link-button" data-action="new-offer" data-id="${x.id}">Add offer</button></td></tr>`).join('')||`<tr><td colspan="5">No listings yet. Add a property after verification.</td></tr>`}</tbody></table></div><div class="callout blue" style="margin-top:14px">${icon('shield',15)} Listing updates return to admin review before they reappear in search. The local build accepts HTTPS image links; multi-image upload and malware scanning are not connected.</div>`;}
function partnerOffers(p){const offers=p.properties.flatMap(prop=>prop.offers.map(o=>({...o,property_name:prop.name})));return offers.length?`<div class="table-wrap"><table><thead><tr><th>Offer</th><th>Property</th><th>Discount</th><th>Ends</th><th></th></tr></thead><tbody>${offers.map(o=>`<tr><td><div class="table-primary">${esc(o.title)}</div><div class="small-muted">${esc(o.terms)}</div></td><td>${esc(o.property_name)}</td><td>${o.kind==='percent'?`${o.value}%`:`${money(o.value)}`}</td><td>${dateFmt(o.valid_until)}</td><td><button class="button danger-soft tiny" data-action="end-offer" data-id="${o.id}">End offer</button></td></tr>`).join('')}</tbody></table></div>`:empty('No active offers','Publish a dated offer for one of your approved listings.','','','spark');}
async function partnerAnalytics(){const a=await api('/partner/analytics');return `<div class="table-wrap"><table><thead><tr><th>Property</th><th>Status</th><th>Views</th><th>Search</th><th>Contact clicks</th><th>Bookings</th></tr></thead><tbody>${a.properties.map(x=>`<tr><td class="table-primary">${esc(x.name)}</td><td>${badge(x.status)}</td><td>${x.views}</td><td>${x.search_appearances}</td><td>${x.contact_clicks}</td><td>Not tracked</td></tr>`).join('')||`<tr><td colspan="6">Add an approved listing to see engagement.</td></tr>`}</tbody></table></div><p class="small-muted" style="margin-top:12px">${esc(a.note)}</p>`;}
function partnerBusiness(p){return `<div class="two-column"><div class="card card-pad"><div class="eyebrow">Verification</div><h2 style="margin:7px 0">${esc(p.business_name)}</h2><div class="budget-row"><span>Representative</span><strong>${esc(p.representative)}</strong></div><div class="budget-row"><span>Contact phone</span><strong>${esc(p.phone)}</strong></div><div class="budget-row"><span>Business type</span><strong>${esc(p.business_type)}</strong></div><div class="budget-row"><span>Address</span><strong>${esc(p.address)}</strong></div><div class="budget-row"><span>Verification status</span>${badge(p.status)}</div><p class="small-muted" style="margin-top:14px">Business profile editing and document evidence upload require the configured identity/document storage provider.</p></div><div class="callout blue">${icon('shield',15)} Admins review partner verification. This demo listing has sample data and is not a real business endorsement.</div></div>`;}

async function renderAdmin(){if(state.user.role!=='admin')return `${pageHead('Administrator access','Restricted workspace','Sign in with an administrator account to access platform review controls.','','')}`;const tab=state.adminTab;let data=await api('/admin/overview');return `${pageHead('Platform administration','Review and keep the community healthy','Partner and listing decisions are made by admins. All moderation actions are recorded in local activity logs.','','')}<div class="stats-grid">${stat('users','Users',data.users,'Registered accounts','blue')}${stat('plane','Trips',data.trips,'All trip plans','')}${stat('building','Partners waiting',data.pending_partners,'Verification review','yellow')}${stat('shield','Content reports',data.open_reports,'Open moderation cases','orange')}</div><div class="tab-row">${[['overview','Overview'],['partners','Partners'],['properties','Properties'],['reviews','Reviews'],['reports','Reports'],['users','Users'],['analytics','Analytics']].map(([k,v])=>`<button class="tab-button ${tab===k?'active':''}" data-action="admin-tab" data-tab="${k}">${v}</button>`).join('')}</div>${tab==='overview'?adminOverview(data):tab==='partners'?await adminPartners():tab==='properties'?await adminProperties():tab==='reviews'?await adminReviews():tab==='reports'?await adminReports():tab==='users'?await adminUsers():await adminAnalytics()}`;}
function adminOverview(d){return `<div class="two-column"><div class="card card-pad"><div class="section-head"><h2>Needs review</h2><span class="badge gold">${d.pending_partners+d.pending_properties+d.pending_reviews+d.open_reports} items</span></div>${[['Partners',d.pending_partners,'partners'],['Property listings',d.pending_properties,'properties'],['Destination reviews',d.pending_reviews,'reviews'],['Content reports',d.open_reports,'reports']].map(([label,num,tab])=>`<div class="budget-row"><span>${label}</span><strong>${num} <button class="link-button" data-action="admin-tab" data-tab="${tab}">Review ${icon('arrow',11)}</button></strong></div>`).join('')}</div><div class="card card-pad"><h3>Recent audit activity</h3>${d.recent_activity?.length?d.recent_activity.slice(0,8).map(a=>`<div class="timeline-row"><div class="timeline-time">${relativeTime(a.created_at)}</div><div><div class="timeline-title">${esc(a.action.replaceAll('.',' '))}</div><div class="timeline-meta">${esc(a.entity)} · ${esc(a.entity_id||'—')}</div></div></div>`).join(''):`<p class="small-muted">Actions will appear here as users plan trips and admins review submissions.</p>`}</div></div><p class="small-muted" style="margin-top:13px">Counts come from the current local database. No distributed production monitoring is connected.</p>`;}
async function adminPartners(){const rows=await api('/admin/partners');return rows.length?`<div class="table-wrap"><table><thead><tr><th>Business</th><th>Representative</th><th>Type</th><th>Status</th><th>Listings</th><th>Decision</th></tr></thead><tbody>${rows.map(x=>`<tr><td><div class="table-primary">${esc(x.business_name)}</div><div class="small-muted">${esc(x.user?.email)}</div></td><td>${esc(x.representative)}<div class="small-muted">${esc(x.phone)}</div></td><td>${esc(x.business_type)}</td><td>${badge(x.status)}</td><td>${x.properties_count}</td><td>${x.status==='pending'?`<div class="table-actions"><button class="button small" data-action="partner-decision" data-id="${x.id}" data-decision="approved">Approve</button><button class="button danger-soft tiny" data-action="partner-decision" data-id="${x.id}" data-decision="rejected">Reject</button></div>`:'—'}</td></tr>`).join('')}</tbody></table></div>`:empty('No partner applications','New partner applications will appear here.','','','building');}
async function adminProperties(){const rows=await api('/admin/properties');return rows.length?`<div class="table-wrap"><table><thead><tr><th>Listing</th><th>Partner</th><th>Price</th><th>Contact route</th><th>Status</th><th>Decision</th></tr></thead><tbody>${rows.map(x=>`<tr><td><div class="table-primary">${esc(x.name)}</div><div class="small-muted">${esc(x.destination)} · ${esc(x.property_type)}</div></td><td>${esc(x.partner_name)}</td><td>${money(x.price_from)} starting</td><td>${x.booking_url?'Website ':''}${x.phone?'Phone ':''}${x.whatsapp?'WhatsApp':''}</td><td>${badge(x.status)}</td><td>${x.status==='pending'?`<div class="table-actions"><button class="button small" data-action="property-decision" data-id="${x.id}" data-decision="approved">Approve</button><button class="button danger-soft tiny" data-action="property-decision" data-id="${x.id}" data-decision="rejected">Reject</button></div>`:'—'}</td></tr>`).join('')}</tbody></table></div>`:empty('No property submissions','Partner listings appear here for independent review.','','','bed');}
async function adminReviews(){const rows=await api('/admin/reviews');return rows.length?`<div class="grid">${rows.map(r=>`<article class="card card-pad"><div class="review-heading"><strong>${esc(r.destination)} · ${esc(r.title||'Review')}</strong><span>${badge(r.status)} · <span class="star">${icon('star',12)}</span> ${r.rating}/5</span></div><p class="small-muted" style="margin:6px 0">${esc(r.author)} · ${relativeTime(r.created_at)} ${r.verified_visit?'· visited':''}</p><p class="review-copy">${esc(r.body)}</p>${r.status==='pending'?`<div class="form-actions"><button class="button small" data-action="review-decision" data-id="${r.id}" data-decision="approved">Approve</button><button class="button danger-soft tiny" data-action="review-decision" data-id="${r.id}" data-decision="rejected">Reject</button></div>`:''}</article>`).join('')}</div>`:empty('No reviews submitted','Community reviews appear here before publication.','','','star');}
async function adminReports(){const rows=await api('/admin/reports');return rows.length?`<div class="table-wrap"><table><thead><tr><th>Content</th><th>Reason</th><th>Submitted</th><th>Status</th><th>Decision</th></tr></thead><tbody>${rows.map(r=>`<tr><td class="table-primary">${esc(r.entity)} #${r.entity_id}</td><td>${esc(r.reason)}</td><td>${dateFmt(r.created_at)}</td><td>${badge(r.status)}</td><td>${r.status==='open'?`<div class="table-actions"><button class="button small" data-action="resolve-report" data-id="${r.id}" data-status="resolved">Resolve</button><button class="button danger-soft tiny" data-action="resolve-report" data-id="${r.id}" data-status="dismissed">Dismiss</button></div>`:'—'}</td></tr>`).join('')}</tbody></table></div>`:empty('No open reports','Reported content will appear here for admin review.','','','shield');}
async function adminUsers() {
  const rows = await api('/admin/users');
  return `<div class="table-wrap"><table><thead><tr><th>Account</th><th>Role</th><th>Verified</th><th>Created</th><th>Manage</th></tr></thead>
    <tbody>${rows.map(user => `<tr><td><div class="table-primary">${esc(user.name)}</div><div class="small-muted">${esc(user.email)}</div></td>
      <td>${badge(user.role)}</td><td>${user.email_verified?'Yes':'No'}</td><td>${dateFmt(user.created_at)}</td>
      <td>${user.id===state.user.id ? 'Current account' :
        `<button class="button secondary tiny" data-action="change-account-role" data-id="${user.id}" data-email="${esc(user.email)}" data-role="${esc(user.role)}">${user.role==='suspended'?'Restore access':'Change role'}</button>
        ${user.role==='suspended'?'':`<button class="button danger-soft tiny" data-action="suspend-user" data-id="${user.id}">Suspend account</button>`}`}</td></tr>`).join('')}</tbody></table></div>`;
}
async function adminAnalytics(){const a=await api('/admin/analytics');return `<div class="two-column"><div class="card card-pad"><h3>Trip lifecycle</h3>${a.trips_by_status.map(x=>`<div class="budget-row"><span>${esc(x.status)}</span><strong>${x.count}</strong></div>`).join('')||'<p class="small-muted">No trips yet.</p>'}</div><div class="card card-pad"><h3>Activity types</h3>${a.activity_by_action.map(x=>`<div class="budget-row"><span>${esc(x.action.replaceAll('.',' '))}</span><strong>${x.count}</strong></div>`).join('')||'<p class="small-muted">No logged activity yet.</p>'}<div class="divider"></div><p class="small-muted">${a.listing_engagement} listing engagement events · local counters only.</p></div></div>`;}

function renderLegal(section){const text={about:['One plan for the group','TripSync is built around the part of travel planning that most often gets scattered: the group decision. Groups, trip responses, shared itineraries and budget notes belong together. This workspace demonstrates those workflows with a local database.','TripSync local development build','No live booking, routing or weather provider is connected. An optional LLM can answer travel questions, while recommendations stay grounded in the available catalogue and clearly label missing data.'],privacy:['Privacy in this local build','TripSync stores account details, group invitations, trip plans, reviews, expenses, notifications and documents in its configured database. Contact lists are not imported.','Local data and files','Personal uploaded files are owner-only; trip-linked files are available to the organiser and participating members. Server copies are Fernet-encrypted at rest, and offline browser copies are passphrase-encrypted per device. Configure and back up DOCUMENT_ENCRYPTION_KEY safely. Downloaded copies cannot be recalled. ClamAV and private object storage need deployment configuration and verification. Use synthetic files for this demo.','AI and sharing','The concierge stores conversation turns under the signed-in user. When a server LLM provider is configured, it receives the current prompt, extracted trip constraints, and limited source facts; previous chat turns and account profiles are not sent. Without a provider key, place ranking uses local rules and open-ended answers are limited. Avoid entering sensitive personal data. Trip sharing follows trip membership checks.'],terms:['Use the plan as a plan','TripSync coordinates people and travel ideas. It is not a booking agent, payment service or guarantee of a provider’s availability, price or safety.','External reservations','Dropping a TripSync plan does not cancel bookings made independently through external providers. Contact each provider about its cancellation rules.','Sample catalogue','Development listings, images, prices, reviews and destination ranges are illustrative examples. Verify information with the original source before you travel.']}[section];return `${pageHead('TripSync information',text[0],text[1],'','')}<div class="card card-pad" style="max-width:750px"><h2>${esc(text[2])}</h2><p class="page-subtitle">${esc(text[3])}</p>${text.slice(4).map((x,i)=>i%2===0?`<h3 style="margin:19px 0 7px">${esc(x)}</h3>`:`<p class="page-subtitle">${esc(x)}</p>`).join('')}<div class="divider"></div><button class="button secondary small" data-page="home">Return to your workspace ${icon('arrow',12)}</button></div>`;}

function openModal(title, subtitle, body, wide=false){
  $('#modal-root').innerHTML=`<div class="modal-backdrop" data-action="backdrop-close"><section class="modal ${wide?'wide':''}" role="dialog" aria-modal="true" aria-labelledby="modal-title"><header class="modal-head"><div><h2 id="modal-title">${esc(title)}</h2><p>${esc(subtitle||'')}</p></div><button class="modal-x" data-action="modal-close" aria-label="Close dialog">${icon('close',16)}</button></header><div class="modal-body">${body}</div></section></div>`;
  $('.modal-backdrop')?.addEventListener('click',e=>{if(e.target.classList.contains('modal-backdrop'))closeModal()});
  document.addEventListener('keydown',modalEscape,{once:true});
  $('.modal input:not([type=hidden]), .modal select, .modal textarea')?.focus({preventScroll:true});
}
function modalEscape(e){if(e.key==='Escape')closeModal();else document.addEventListener('keydown',modalEscape,{once:true});}
function closeModal(){ $('#modal-root').innerHTML=''; }
function field(label,name,type='text',opts={}){return `<div class="field ${opts.full?'full':''}"><label for="f-${name}">${esc(label)}</label>${type==='textarea'?`<textarea id="f-${name}" name="${name}" ${opts.required?'required':''} maxlength="${opts.max||2000}" placeholder="${esc(opts.placeholder||'')}">${esc(opts.value||'')}</textarea>`:type==='select'?`<select id="f-${name}" name="${name}" ${opts.required?'required':''}>${opts.options.map(([v,l])=>`<option value="${esc(v)}">${esc(l)}</option>`).join('')}</select>`:`<input id="f-${name}" name="${name}" type="${type}" ${opts.required?'required':''} ${opts.min!==undefined?`min="${opts.min}"`:''} ${opts.max!==undefined?`max="${opts.max}"`:''} ${opts.step!==undefined?`step="${opts.step}"`:''} maxlength="${opts.maxLen||''}" value="${esc(opts.value||'')}" placeholder="${esc(opts.placeholder||'')}">`}</div>`;}
function modalForm(form,inside,submit='Save',cancel=true){return `<form data-form="${form}">${inside}<div class="form-actions">${cancel?`<button class="button secondary" type="button" data-action="modal-close">Cancel</button>`:''}<button class="button" type="submit">${submit}</button></div></form>`;}

async function createTripModal(groupId=null){
  const groups=await api('/groups');state.groupsData=groups;
  const groupOptions=[['','No group yet'],...groups.map(g=>[String(g.id),g.name])];
  const body=`<div class="callout blue" style="margin-bottom:15px">${icon('users',14)} Group members become suggested invitees. They still need to respond separately to this trip.</div><div class="form-grid">${field('Trip name','name','text',{required:true,maxLen:140,placeholder:'A long weekend in the hills'})}${field('Destination (optional)','destination','text',{maxLen:120,placeholder:'Leave open while the group decides'})}${field('Departing from','departure','text',{maxLen:120,placeholder:'City or region'})}${field('Group','group_id','select',{options:groupOptions})}${field('Start date','start_date','date')}${field('End date','end_date','date')}${field('Estimated budget per person · ₹','budget_pp','number',{min:0,value:'15000'})}${field('Response deadline','deadline','date')}${field('Expected group size','expected_size','number',{min:1,max:100,value:'5'})}${field('Minimum people to confirm','minimum_size','number',{min:1,max:100,value:'3'})}${field('Stay preference','accommodation','select',{options:['Any','Hotel','Resort','Villa','Homestay','Hostel'].map(x=>[x,x])})}${field('Description','description','textarea',{full:true,max:1500,placeholder:'What kind of trip should this be?'})}<div class="field full"><label>Interests</label><div class="tag-row">${['Nature','Food','Culture','Adventure','Beach','Rest'].map(x=>`<label class="tag"><input type="checkbox" name="interests" value="${x}"> ${x}</label>`).join('')}</div></div>${field('Plan visibility','privacy','select',{options:[['invite','Invite only'],['group','Group members'],['public','Public preview (workspace requires an invitation)']]})}</div>`;
  openModal('Create a trip','Start with a few details. Dates and destination can be refined with your group.',modalForm('trip-create',body,'Create shared plan',true),true);
  if(groupId){const select=$('#f-group_id');if(select)select.value=String(groupId);}
}
async function inviteGroupModal(groupId){openModal('Invite a contact','Enter one email address. The whole address book is never imported.',modalForm('group-invite',`${field('Name (optional)','name','text',{maxLen:100,placeholder:'Their name'})}<div style="height:12px"></div>${field('Email address','email','email',{required:true,maxLen:320,placeholder:'friend@example.com'})}<input type="hidden" name="group_id" value="${groupId}">`,'Create invitation',true));}
async function inviteTripModal(tripId){openModal('Invite a participant','They will be invited to this trip plan. An existing group membership does not confirm their participation.',modalForm('trip-invite',`${field('Name (optional)','name','text',{maxLen:100,placeholder:'Their name'})}<div style="height:12px"></div>${field('Email address','email','email',{required:true,maxLen:320,placeholder:'friend@example.com'})}<input type="hidden" name="trip_id" value="${tripId}">`,'Invite to trip',true));}
function addItineraryModal(tripId){openModal('Suggest an itinerary item','Your group can react to the idea in the shared trip plan.',modalForm('itinerary-add',`<div class="form-grid">${field('Activity or place','title','text',{required:true,maxLen:160,placeholder:'Early tea trail'})}${field('Day number','day','number',{required:true,min:1,max:60,value:'1'})}${field('Time','time','time')}${field('Location','location','text',{maxLen:160})}${field('Estimated cost · ₹','cost','number',{min:0,value:'0'})}${field('Helpful link','url','url',{maxLen:500,placeholder:'https://…'})}${field('Notes','description','textarea',{full:true,max:1600})}<input type="hidden" name="trip_id" value="${tripId}"></div>`,'Add suggestion',true),true);}
function reminderModal(tripId,itemId){const localDefault=new Date(Date.now()+3600000-Date.now()%60000);const localValue=new Date(localDefault.getTime()-localDefault.getTimezoneOffset()*60000).toISOString().slice(0,16);openModal('Remind the trip group','TripSync creates an in-app notification when the reminder is due. On configured mobile builds, members who opt in can also receive a push alert.',modalForm('reminder-create',`<div class="grid">${field('Reminder date and time','remind_at','datetime-local',{required:true,value:localValue})}<input type="hidden" name="trip_id" value="${tripId}"><input type="hidden" name="item_id" value="${itemId}"><p class="small-muted">Choose a time before you need to confirm this booking or activity. The app uses your device timezone and stores the reminder in UTC.</p></div>`,'Schedule reminder',true));}
function pollModal(tripId){openModal('Ask the group','Add a question and at least two distinct choices.',modalForm('poll-create',`<div class="grid">${field('Poll question','question','text',{required:true,maxLen:240,placeholder:'Which afternoon should stay free?'})}${field('First choice','choice1','text',{required:true,maxLen:100,placeholder:'Saturday'})}${field('Second choice','choice2','text',{required:true,maxLen:100,placeholder:'Sunday'})}${field('Third choice (optional)','choice3','text',{maxLen:100,placeholder:'Add another option'})}${field('Voting closes','deadline','date')}<label class="checkline"><input type="checkbox" name="multi_select"> Allow multiple selections</label><input type="hidden" name="trip_id" value="${tripId}"></div>`,'Create poll',true));}
function compromisePlannerModal(trip){const tripDays=trip.start_date&&trip.end_date?Math.ceil((Date.parse(`${trip.end_date}T00:00:00Z`)-Date.parse(`${trip.start_date}T00:00:00Z`))/86400000)+1:3;const dayCount=Number.isFinite(tripDays)?Math.max(1,Math.min(30,tripDays)):3;const body=`<div class="callout blue" style="margin-bottom:14px">Enter estimates for each place. TripSync compares one-place visits with a visit to both, without increasing the trip’s per-person budget.</div><div class="eyebrow" style="margin:4px 0 9px">Place A</div><div class="form-grid">${field('Place name','place_a','text',{required:true,maxLen:120,placeholder:'Waterfall viewpoint'})}${field('Visit cost per person · ₹','cost_a_pp','number',{required:true,min:0,value:''})}${field('Transport to and from stay per person · ₹','transport_a_pp','number',{required:true,min:0,value:''})}${field('One-way travel from stay · minutes','minutes_a','number',{required:true,min:0,max:1440,value:'30'})}${field('Time at this place · hours','hours_a','number',{required:true,min:0,max:24,step:0.5,value:'2'})}</div><div class="eyebrow" style="margin:18px 0 9px">Place B</div><div class="form-grid">${field('Place name','place_b','text',{required:true,maxLen:120,placeholder:'Tea museum'})}${field('Visit cost per person · ₹','cost_b_pp','number',{required:true,min:0,value:''})}${field('Transport to and from stay per person · ₹','transport_b_pp','number',{required:true,min:0,value:''})}${field('One-way travel from stay · minutes','minutes_b','number',{required:true,min:0,max:1440,value:'45'})}${field('Time at this place · hours','hours_b','number',{required:true,min:0,max:24,step:0.5,value:'2'})}</div><div class="eyebrow" style="margin:18px 0 9px">Try both and check the shared limits</div><div class="form-grid">${field('Travel time between A and B · minutes','minutes_between','number',{required:true,min:0,max:1440,value:'30'})}${field('Transport for visiting both · per person ₹','transport_both_pp','number',{required:true,min:0,value:''})}${field('Trip budget per person · ₹','budget_pp','number',{required:true,min:1,value:String(trip.budget_pp||'')})}${field('Already planned spend per person · ₹','other_spend_pp','number',{required:true,min:0,value:'0'})}${field('Trip days','days','number',{required:true,min:1,max:30,value:String(dayCount)})}${field('Usable outing hours per day','hours_per_day','number',{required:true,min:1,max:24,step:0.5,value:'8'})}<p class="small-muted full">For both places, enter the combined transport estimate. Time and price are your estimates, not live maps or quotes.</p><input type="hidden" name="trip_id" value="${trip.id}"></div>`;openModal('Resolve a group split','Compare each suggestion and see whether a shared visit to both fits.',modalForm('compromise-plan',body,'Compare options',true),true);}
function compromiseResultModal(result,tripId){state.compromisePlan=result;state.compromiseTripId=Number(tripId);const cards=Object.entries(result.candidates).map(([key,item])=>`<article class="card card-pad" style="margin-bottom:10px"><div class="section-head"><h3 style="margin:0">${esc(key==='both'?'Visit both':item.name)}</h3>${badge(item.feasible?'Fits':'Does not fit')}</div><div class="budget-row"><span>Estimated total per person</span><strong>${money(item.total_per_person)}</strong></div><div class="budget-row"><span>${item.remaining_per_person>=0?'Budget left':'Over budget by'}</span><strong>${money(Math.abs(item.remaining_per_person))}</strong></div><div class="budget-row"><span>Estimated outing time</span><strong>${item.hours} hours${item.schedule?` · ${esc(item.schedule)}`:''}</strong></div><div class="small-muted" style="margin-top:8px">Budget: ${item.within_budget?'fits':'over limit'} · Time: ${item.within_time?'fits':'over limit'}</div></article>`).join('');const voteButton=result.vote_options.length>=2?`<button class="button" data-action="compromise-start-vote">Open a group vote</button>`:'';openModal('Your group’s options',result.recommendation,`<div>${cards}</div><div class="callout blue" style="margin-top:12px">${esc(result.assumptions)}</div><div class="form-actions"><button class="button secondary" data-action="modal-close">Close</button>${voteButton}</div>`,true);}
function expenseModal(trip){
  const members=trip.members.filter(m=>m.user_id && m.workspace_access);
  const options=members.map(m=>`<label class="check-invited"><span class="checkline"><input type="checkbox" name="participants" value="${m.user_id}" ${['interested','organizer'].includes(m.interest)?'checked':''}><strong>${esc(m.name)}</strong></span><span class="small-muted">${m.role==='organizer'?'organiser':esc(m.interest)}</span></label>`).join('');
  openModal('Add a group expense','Keep the receipt amount in its local currency. Group balances and settle-up suggestions use INR.',modalForm('expense-create',`<div class="form-grid">${field('Expense name','title','text',{required:true,maxLen:160,placeholder:'Dinner or fuel'})}${field('Category','category','select',{options:['Transport','Stay','Food','Activity','Other'].map(x=>[x,x])})}${field('Receipt amount','amount','number',{required:true,min:.01,step:.01,value:''})}${field('Receipt currency','currency','select',{options:['INR','USD','EUR','GBP'].map(x=>[x,x])})}${field('INR per 1 unit of receipt currency','exchange_rate_to_inr','number',{required:true,min:.000001,step:'any',value:'1',placeholder:'Use 1 for INR'})}<input type="hidden" name="exchange_rate_source" value="identity conversion"><input type="hidden" name="exchange_rate_date" value=""><div class="field full"><button type="button" class="link-button" data-action="fetch-fx">Fetch dated reference rate</button><span class="small-muted" id="fx-reference-note">Reference only; use your receipt/card conversion when available.</span></div>${field('Paid by','payer_id','select',{options:members.map(m=>[String(m.user_id),m.user_id===state.user.id?`${m.name} (you)`:m.name])})}<div class="field full"><span class="label">Share equally between</span><div>${options}</div></div>${field('Split details for custom shares (optional)','custom_shares','text',{maxLen:1000,placeholder:'Example: 12:500, 13:300'})}<p class="small-muted full">Custom shares are entered in the receipt currency using user ID:amount pairs. Leave blank to split equally. Dated FX quotes are reference rates, not bank/card rates.</p><input type="hidden" name="trip_id" value="${trip.id}"></div>`,'Save expense',true),true);
}
function reviewModal(slug){openModal('Write a destination review','Share a useful, specific note. Reviews enter a moderation queue before publication.',modalForm('review-create',`<div class="form-grid">${field('Overall rating · 1 to 5','rating','number',{required:true,min:1,max:5,value:'5'})}${field('Short title','title','text',{maxLen:140,placeholder:'A quiet morning is worth it'})}${field('Your review','body','textarea',{required:true,max:3000,placeholder:'What should another traveller know about visiting?'})}<div class="field full"><span class="label">Visited this destination?</span><label class="checkline"><input type="checkbox" name="visited"> I have visited. This is a self-reported visit; TripSync does not track my location.</label></div><input type="hidden" name="slug" value="${esc(slug)}"></div>`,'Submit for review',true),true);}
function reportModal(entity,id){openModal('Report this content','Tell the moderation team what needs a closer look.',modalForm('report-create',`${field('Reason','reason','textarea',{required:true,max:240,placeholder:'Describe the concern'})}<input type="hidden" name="entity" value="${esc(entity)}"><input type="hidden" name="entity_id" value="${id}">`,'Send report',true));}
function propertyModal(editId=null){const edit=editId?state.partnerProfile?.properties.find(p=>p.id===Number(editId)):null;const amenities=['Wi-Fi','Parking','Pool','Private pool','Kitchen','AC','Pets welcome','Family friendly','Accessible','Mountain view'];const body=`<div class="form-grid">${field('Property name','name','text',{required:true,maxLen:180,value:edit?.name||''})}${field('Destination','destination','text',{required:true,maxLen:120,value:edit?.destination||''})}${field('State','state','text',{maxLen:80,value:edit?.state||''})}${field('Property type','property_type','select',{options:['Hotel','Resort','Villa','Homestay','Guest house','Hostel','Service apartment','Eco-stay'].map(x=>[x,x])})}${field('Starting price per night · ₹','price_from','number',{required:true,min:0,value:edit?.price_from||''})}${field('Capacity','capacity','number',{required:true,min:1,max:1000,value:edit?.capacity||'2'})}${field('Number of rooms','rooms','number',{required:true,min:1,max:200,value:edit?.rooms||'1'})}${field('Official HTTPS website','booking_url','url',{maxLen:500,value:edit?.booking_url||'',placeholder:'https://your-property.example'})}${field('Phone','phone','tel',{maxLen:30,value:edit?.phone||''})}${field('WhatsApp number','whatsapp','tel',{maxLen:30,value:edit?.whatsapp||''})}${field('Cover image HTTPS link','image','url',{maxLen:500,value:edit?.image||'',placeholder:'https://…'})}${field('Description','description','textarea',{required:true,max:3000,full:true,value:edit?.description||''})}<div class="field full"><span class="label">Amenities and facilities</span><div class="tag-row">${amenities.map(x=>`<label class="tag"><input type="checkbox" name="amenities" value="${x}" ${(edit?.amenities||[]).includes(x)?'checked':''}> ${x}</label>`).join('')}</div></div><label class="checkline full"><input name="private_pool" type="checkbox" ${edit?.private_pool?'checked':''}> Private pool (only select if guests have exclusive access)</label>${edit?`<input type="hidden" name="property_id" value="${edit.id}">`:''}</div><p class="small-muted" style="margin-top:10px">Listings require admin approval. Add at least one official website, phone or WhatsApp contact. Image upload and virus scanning are not connected.</p>`;openModal(edit?'Edit property listing':'Add a property','Provide accurate details and a direct contact route.',modalForm(edit?'property-edit':'property-create',body,edit?'Submit changes for review':'Submit property for review',true),true);}
function offerModal(propertyId){openModal('Create an offer','A dated offer appears active only through its published validity date.',modalForm('offer-create',`<div class="form-grid">${field('Offer title','title','text',{required:true,maxLen:140,placeholder:'Stay 3 nights, save 10%'})}${field('Discount type','kind','select',{options:[['percent','Percentage'],['fixed','Fixed rupee amount']]})}${field('Discount value','value','number',{required:true,min:.01,step:.01})}${field('Valid through','valid_until','date',{required:true})}${field('Terms and restrictions','terms','textarea',{max:1200,full:true,placeholder:'Room or stay-date restrictions'})}<input type="hidden" name="property_id" value="${propertyId}"></div>`,'Publish offer',true));}
function shortlistModal(kind,id){const trips=state.dashboardData?.trips||[];openModal('Save this idea to a trip','This adds a visible idea to that trip’s shared itinerary and notifies its participants.',trips.length?modalForm('shortlist-save',`<div class="grid">${field('Trip','trip_id','select',{required:true,options:trips.filter(t=>!['dropped','completed'].includes(t.status)).map(t=>[String(t.id),`${t.name}${t.destination?` · ${t.destination}`:''}`])})}<input type="hidden" name="entity_type" value="${kind}"><input type="hidden" name="entity_id" value="${esc(id)}"></div>`,'Share with trip',true):`<p class="small-muted">Create a trip first, then save this idea to its shared shortlist.</p><button class="button" data-action="create-trip">Create a trip</button>`,false);}

async function submitForm(event){
  const form=event.target.closest('form[data-form]');if(!form)return;if(form.dataset.submitting==='true'){event.preventDefault();return;}event.preventDefault();form.dataset.submitting='true';
  const fd=new FormData(form);const value=name=>String(fd.get(name)||'').trim();const num=name=>value(name)===''?undefined:Number(value(name));const list=name=>fd.getAll(name).map(String);const formType=form.dataset.form;const button=form.querySelector('[type=submit]');if(button){button.disabled=true;button.dataset.old=button.innerHTML;button.innerHTML='<span class="spinner" style="width:13px;height:13px;border-width:2px"></span> Saving…';}
  try{
    if(formType==='login'||formType==='register'){
      const data={email:value('email'),password:String(fd.get('password')??'')};if(formType==='register')data.name=value('name');const res=await api(`/auth/${formType==='login'?'login':'register'}`,{method:'POST',body:data});state.token=res.access_token;state.user=res.user;sessionStorage.setItem('tripsync_token',state.token);selectStartingPage();toast(formType==='register'?'Account created. Email verification delivery needs configuration.':'Welcome back.');await renderPage();window.scrollTo(0,0);pollNotifications();return;
    }
    if(formType==='trip-create'){
      const data={name:value('name'),destination:value('destination'),departure:value('departure'),group_id:num('group_id'),start_date:value('start_date'),end_date:value('end_date'),budget_pp:num('budget_pp')||0,deadline:value('deadline'),expected_size:num('expected_size')||4,minimum_size:num('minimum_size')||2,accommodation:value('accommodation'),description:value('description'),interests:list('interests'),privacy:value('privacy')};const trip=await api('/trips',{method:'POST',body:data});closeModal();state.selectedTrip=trip.id;state.tripTab='overview';state.page='trip-detail';toast('Shared trip plan created.');await renderPage();return;
    }
    if(formType==='stay-search'){
      state.stayFilter={destination:value('destination'),property_type:value('property_type'),max_price:value('max_price'),guests:value('guests'),private_pool:fd.has('private_pool')};
      await renderPage();
      return;
    }
    if(formType==='group-create'){const g=await api('/groups',{method:'POST',body:{name:value('name'),description:value('description'),category:value('category')}});closeModal();state.selectedGroup=g.id;state.page='group-detail';toast('Travel group created.');await renderPage();return;}
    if(formType==='extend-deadline'||formType==='drop-trip'){if(await submitModalUtility(formType,form))return;}
    if(formType==='group-invite'){const groupId=value('group_id');const invite=await api(`/groups/${groupId}/invitations`,{method:'POST',body:{name:value('name'),email:value('email')}});closeModal();const url=`${location.origin}${invite.share_url}`;openModal('Invitation link ready','Email delivery is not configured. Copy and send this seven-day link privately.',`<div class="field"><label>Shareable group invitation</label><input id="invite-link" readonly value="${esc(url)}"></div><div class="callout blue" style="margin-top:12px">${icon('clock',14)} Expires ${dateFmt(invite.invite_expires_at,{month:'short',day:'numeric',year:'numeric'})}. The invited person signs in with this email and accepts the invitation.</div><div class="form-actions"><button class="button secondary" data-action="modal-close">Close</button><button class="button" data-action="copy-invite">${icon('link',13)} Copy link</button></div>`);toast('Invitation created. Share the private link directly.');return;}
    if(formType==='trip-invite'){const member=await api(`/trips/${value('trip_id')}/members`,{method:'POST',body:{name:value('name'),email:value('email')}});closeModal();const url=`${location.origin}${member.share_url}`;openModal('Trip invitation ready','Email delivery is not configured. Copy and send this expiring link privately.',`<div class="field"><label>Shareable trip invitation</label><input id="invite-link" readonly value="${esc(url)}"></div><div class="callout blue" style="margin-top:12px">${icon('clock',14)} Link expires ${dateFmt(member.invite_expires_at,{month:'short',day:'numeric',year:'numeric'})}. The invited person signs in with this email and responds to the trip.</div><div class="form-actions"><button class="button secondary" data-action="modal-close">Close</button><button class="button" data-action="copy-invite">${icon('link',13)} Copy link</button></div>`);toast('Trip invitation created.');await renderPage();return;}
    if(formType==='itinerary-add'){const tid=value('trip_id');const data={title:value('title'),day:num('day'),time:value('time'),location:value('location'),cost:num('cost')||0,url:value('url'),description:value('description')};await api(`/trips/${tid}/itinerary`,{method:'POST',body:data});closeModal();state.tripTab='itinerary';toast('Itinerary suggestion added.');await renderPage();return;}
    if(formType==='reminder-create'){const tid=value('trip_id'),item=value('item_id'),remindAt=new Date(value('remind_at'));if(Number.isNaN(remindAt.getTime()))throw new Error('Choose a valid reminder time.');await api(`/trips/${tid}/itinerary/${item}/reminders`,{method:'POST',body:{remind_at:remindAt.toISOString()}});closeModal();toast('Reminder scheduled for participating group members.');await renderPage();return;}
    if(formType==='compromise-plan'){
      const tid=value('trip_id');
      const data={place_a:value('place_a'),place_b:value('place_b')};
      for(const key of ['budget_pp','other_spend_pp','cost_a_pp','cost_b_pp','transport_a_pp','transport_b_pp','transport_both_pp','minutes_a','minutes_b','minutes_between','hours_a','hours_b','days','hours_per_day'])data[key]=num(key);
      const result=await api(`/trips/${tid}/compromise-plan`,{method:'POST',body:data});
      closeModal();
      compromiseResultModal(result,tid);
      return;
    }
    if(formType==='poll-create'){const tid=value('trip_id');const choices=[value('choice1'),value('choice2'),value('choice3')].filter(Boolean);await api(`/trips/${tid}/polls`,{method:'POST',body:{question:value('question'),choices,deadline:value('deadline'),multi_select:fd.has('multi_select')}});closeModal();state.tripTab='polls';toast('Poll opened for your group.');await renderPage();return;}
    if(formType==='poll-vote'){const tid=value('trip_id'),pid=value('poll_id');const choices=fd.getAll('choices').map(String);const payload=choices.length?{choices}:{choice:value('choice')};await api(`/trips/${tid}/polls/${pid}/vote`,{method:'POST',body:payload});toast('Your poll vote is recorded.');await renderPage();return;}
    if(formType==='settlement-create'){const tid=state.tripData.id,from=num('from_user_id'),to=num('to_user_id');if(from===to)throw new Error('Choose two different trip participants.');await api(`/trips/${tid}/settlements`,{method:'POST',body:{from_user_id:from,to_user_id:to,amount:num('amount'),note:value('note')}});toast('Settlement proposed. No payment was sent.');await renderPage();return;}
    if(formType==='expense-create'){const tid=value('trip_id'),participants=list('participants').map(Number),custom=value('custom_shares');let shares; if(custom){shares={};custom.split(',').forEach(pair=>{const [id,amount]=pair.trim().split(':');if(id&&amount)shares[id.trim()]=Number(amount.trim())});}await api(`/trips/${tid}/expenses`,{method:'POST',body:{title:value('title'),category:value('category'),amount:num('amount'),currency:value('currency'),exchange_rate_to_inr:num('exchange_rate_to_inr'),exchange_rate_source:value('exchange_rate_source'),exchange_rate_date:value('exchange_rate_date'),payer_id:num('payer_id'),participants,shares}});closeModal();state.tripTab='expenses';toast('Expense saved. Balances are shown in INR; TripSync did not move money.');await renderPage();return;}
    if(formType==='review-create'){const slug=value('slug');await api(`/destinations/${encodeURIComponent(slug)}/reviews`,{method:'POST',body:{rating:num('rating'),title:value('title'),body:value('body'),visited:fd.has('visited'),dimensions:{}}});closeModal();toast('Review submitted for moderation.');await renderPage();return;}
    if(formType==='report-create'){await api('/reports',{method:'POST',body:{entity:value('entity'),entity_id:num('entity_id'),reason:value('reason')}});closeModal();toast('Report sent to moderation.');await renderPage();return;}
    if(formType==='partner-register'){await api('/partners/register',{method:'POST',body:{business_name:value('business_name'),representative:value('representative'),phone:value('phone'),address:value('address'),business_type:value('business_type')}});toast('Partner application submitted for independent review.');state.page='partner';await renderPage();return;}
    if(formType==='property-create'||formType==='property-edit'){const data={name:value('name'),destination:value('destination'),state:value('state'),property_type:value('property_type'),description:value('description'),price_from:num('price_from'),capacity:num('capacity'),rooms:num('rooms'),amenities:list('amenities'),private_pool:fd.has('private_pool'),booking_url:value('booking_url'),phone:value('phone'),whatsapp:value('whatsapp'),image:value('image')};if(formType==='property-create')await api('/partner/properties',{method:'POST',body:data});else await api(`/partner/properties/${value('property_id')}`,{method:'PATCH',body:data});closeModal();toast(formType==='property-create'?'Property submitted for approval.':'Listing changes submitted for review.');await renderPage();return;}
    if(formType==='offer-create'){const id=value('property_id');await api(`/partner/properties/${id}/offers`,{method:'POST',body:{title:value('title'),kind:value('kind'),value:num('value'),valid_until:value('valid_until'),terms:value('terms')}});closeModal();state.partnerTab='offers';toast('Offer published.');await renderPage();return;}
    if(formType==='profile'){const interests=list('interest');const user=await api('/profile',{method:'PATCH',body:{name:value('name'),preferences:{budget:value('budget'),style:value('style'),interests,accommodation:value('accommodation'),food:value('food')}}});state.user=user;toast('Profile preferences saved.');await renderPage();return;}
    if(formType==='budget'){const data={destination:value('destination'),month:value('month'),days:num('days'),group_size:num('group_size'),transport_mode:value('transport_mode')};for(const k of ['transport_per_person','stay_per_night_group','food_per_person_day','activities_per_person_day'])if(value(k))data[k]=num(k);state.budgetResult=await api('/ai/budget-estimate',{method:'POST',body:data});toast('Budget range calculated using sample references.');await renderPage();return;}
    if(formType==='compare'){const destinations=list('destinations');state.compareResult=await api('/ai/compare-destinations',{method:'POST',body:{destinations,days:num('days'),group_size:num('group_size'),month:value('month')}});toast('Destination estimates compared.');await renderPage();return;}
    if(formType==='concierge'){const message=value('message');if(!message)return;state.aiTurns.push({role:'user',text:message});$('#ai-message').value='';$('#chat-area').innerHTML=state.aiTurns.map(t=>`<div class="chat-bubble ${t.role==='user'?'user':''}">${esc(t.text)}</div>`).join('')+`<div class="chat-bubble">Looking for places that fit your trip…</div>`;$('#chat-area').scrollTop=$('#chat-area').scrollHeight;const result=await api('/ai/concierge',{method:'POST',body:{message,conversation_id:state.aiConversation}});state.aiConversation=result.conversation_id;state.aiProvider=result.provider;state.aiLastResult=result;state.aiResults=result.recommendations||[...(result.destinations||[]),...(result.attractions||[]),...(result.properties||[])];state.aiTurns.push({role:'assistant',text:result.explanation});window.TripSyncMFE?.emit('ai:recommended',{run_id:result.run_id});await renderPage();return;}
    if(formType==='shortlist-save'){const item=await api('/ai/shortlist',{method:'POST',body:{trip_id:num('trip_id'),entity_type:value('entity_type'),entity_id:value('entity_id')}});closeModal();state.page='trip-detail';state.selectedTrip=num('trip_id');state.tripTab='itinerary';toast('Idea shared to the trip itinerary.');await renderPage();return;}
    if(formType==='trip-comment'){const tid=value('trip_id');await api(`/trips/${tid}/discussion`,{method:'POST',body:{body:value('body')}});state.tripTab='discussion';toast('Note added to the trip discussion.');await renderPage();return;}
    if(formType==='document'){const file=fd.get('file');const tid=value('trip_id');const formData=new FormData();formData.append('file',file);formData.append('confirm_shared',fd.has('confirm_shared')?'true':'false');await api(`/documents${tid?`?trip_id=${encodeURIComponent(tid)}`:''}`,{method:'POST',body:formData});toast(tid?'Document shared with participating trip members.':'Private document uploaded.');await renderPage();return;}
    if(formType==='reset-request'){const res=await api('/auth/password-reset/request',{method:'POST',body:{email:value('email')}});closeModal();const resetToken=res.development_reset_token;if(resetToken){openModal('Development reset token','Email delivery is not configured. This single-use development token expires in 30 minutes.',modalForm('reset-confirm',`${field('Temporary reset token','token','text',{required:true,maxLen:200,value:resetToken})}<div style="height:10px"></div>${field('New password','password','password',{required:true,min:8,maxLen:128,placeholder:'At least 8 characters'})}`,'Update password',false));}else toast(res.message);return;}
    if(formType==='reset-confirm'){await api('/auth/password-reset/confirm',{method:'POST',body:{token:value('token'),password:String(fd.get('password')??'')}});closeModal();toast('Password updated. Sign in with the new password.');signOut(false);return;}
    if(formType==='admin-role'){
      const role = value('role');
      if (!role) throw new Error('Select an account role.');
      await api(`/admin/users/${num('user_id')}`, {method:'PATCH', body:{role}});
      closeModal();
      toast('Account role updated.');
      await renderPage();
      return;
    }
    toast('This form is not available in the current workspace.','error');
  }catch(err){form.dataset.submitting='false';toast(err.message,'error');if(button){button.disabled=false;button.innerHTML=button.dataset.old||'Try again';}return;}
}

async function handleClick(event){
  const pageButton=event.target.closest('[data-page]');
  if(pageButton){
    event.preventDefault();
    if(pageButton.closest('#modal-root')) closeModal();
    go(pageButton.dataset.page);
    return;
  }
  const el=event.target.closest('[data-action]');if(!el)return;const action=el.dataset.action,id=el.dataset.id;
  try{
    if(action==='modal-close'){closeModal();return;}
    if(action==='backdrop-close'){if(event.target===el)closeModal();return;}
    if(action==='auth-toggle'){renderAuth(el.dataset.register==='true');window.scrollTo(0,0);return;}
    if(action==='landing-auth'){state.afterAuth={page:el.dataset.next,destination:el.dataset.destination};renderAuth(el.dataset.register==='true');window.scrollTo(0,0);return;}
    if(action==='show-landing'){state.afterAuth=null;history.replaceState({},'','/');renderLanding();window.scrollTo(0,0);return;}
    if(action==='signout'){signOut();return;}
    if(action==='create-trip'){await createTripModal();return;}
    if(action==='create-trip-from-group'){await createTripModal(id);return;}
    if(action==='create-group'){openModal('Create a travel group','Create a reusable circle. You can invite contacts individually after creating it.',modalForm('group-create',`<div class="grid">${field('Group name','name','text',{required:true,maxLen:120,placeholder:'The weekend crew'})}${field('Category','category','select',{options:['Friends','Family','College Friends','Office Colleagues','Adventure Group','Travel Community','Custom'].map(x=>[x,x])})}${field('Description','description','textarea',{max:1200,placeholder:'What brings this group together?'})}</div>`,'Create group',true));return;}
    if(action==='open-trip'){state.selectedTrip=Number(id);state.tripTab='overview';state.page='trip-detail';await renderPage();return;}
    if(action==='open-group'){if(!id){go('groups');return;}state.selectedGroup=Number(id);state.page='group-detail';await renderPage();return;}
    if(action==='respond-invite'){if(state.inviteType==='trip'){await api(`/trips/invitations/${encodeURIComponent(state.inviteToken)}/respond`,{method:'POST',body:{interest:el.dataset.value}});toast('Your trip invitation response was saved.');}else{await api(`/groups/invitations/${encodeURIComponent(state.inviteToken)}/respond`,{method:'POST',body:{action:el.dataset.value}});toast(el.dataset.value==='accept'?'You joined the travel group.':'Invitation declined.');}state.page=state.inviteType==='trip'?'trips':'groups';history.replaceState({},'',`/${state.page}`);await renderPage();return;}
    if(action==='trip-tab'){state.tripTab=el.dataset.tab;await renderPage();return;}
    if(action==='invite-group'){await inviteGroupModal(id);return;}
    if(action==='invite-trip-member'){await inviteTripModal(id);return;}
    if(action==='member-role'){await api(`/groups/${el.dataset.group}/members/${id}/role`,{method:'POST',body:{role:el.dataset.role}});toast('Group role updated.');await renderPage();return;}
    if(action==='remove-member'){if(!confirm('Remove this person from the reusable group? Their trip responses stay separate.'))return;await api(`/groups/${el.dataset.group}/members/${id}`,{method:'DELETE'});toast('Group member removed.');await renderPage();return;}
    if(action==='interest'){await api(`/trips/${id}/interest`,{method:'POST',body:{interest:el.dataset.value}});toast('Your trip response was saved.');await renderPage();return;}
    if(action==='confirm-trip'){const trip=state.tripData;if(trip.counts.interested<trip.minimum_size&&!confirm(`Only ${trip.counts.interested} people are interested; ${trip.minimum_size} were requested. Continue with fewer?`))return;await api(`/trips/${id}/confirm`,{method:'POST',body:{continue_below_minimum:true}});toast('Trip plan confirmed for your group.');await renderPage();return;}
    if(action==='advance-trip'){await api(`/trips/${id}/transition`,{method:'POST',body:{status:el.dataset.next}});toast(`Trip moved to ${el.dataset.next}.`);await renderPage();return;}
    if(action==='extend-trip'){openModal('Extend the response window','Give invitees more time to respond. The trip is not cancelled automatically.',modalForm('extend-deadline',`${field('New deadline','deadline','date',{required:true,value:state.tripData?.deadline||''})}<input name="trip_id" type="hidden" value="${id}">`,'Extend deadline',true));return;}
    if(action==='drop-trip'){openModal('Drop this TripSync plan','Choose why the group plan is ending. This does not cancel external reservations.',modalForm('drop-trip',`${field('Reason','reason','select',{required:true,options:['Insufficient participants','Budget constraints','Date conflicts','Changed plans','Destination disagreement','Other'].map(x=>[x,x])})}<div class="callout red" style="margin-top:12px">${icon('shield',14)} Cancelling a TripSync plan does not cancel bookings made independently through external providers.</div><input name="trip_id" type="hidden" value="${id}">`,'Drop plan',true));return;}
    if(action==='duplicate-trip'){const t=await api(`/trips/${id}/duplicate`,{method:'POST'});state.selectedTrip=t.id;state.page='trip-detail';state.tripTab='overview';toast('Trip copied. Review its dates and invitees.');await renderPage();return;}
    if(action==='add-itinerary'){addItineraryModal(id);return;}
    if(action==='set-reminder'){reminderModal(el.dataset.trip,id);return;}
    if(action==='compromise-planner'){if(!state.tripData||state.tripData.id!==Number(id))state.tripData=await api(`/trips/${id}`);compromisePlannerModal(state.tripData);return;}
    if(action==='compromise-start-vote'){const result=state.compromisePlan,tid=state.compromiseTripId;if(!result||!tid)throw new Error('Run the comparison again before opening a vote.');const labels=result.vote_options.map(key=>{const item=result.candidates[key],shortName=item.name.length>54?`${item.name.slice(0,51)}…`:item.name;const label=key==='a'?`Place A only: ${shortName}`:key==='b'?`Place B only: ${shortName}`:`Both places: ${shortName}`;return `${label} · ${money(item.total_per_person)}/person`.slice(0,100);});const question=`Split decision: ${result.candidates.a.name} or ${result.candidates.b.name}?`.slice(0,240);await api(`/trips/${tid}/polls`,{method:'POST',body:{question,choices:labels,multi_select:false}});closeModal();state.tripTab='polls';toast('Budget-aware group vote opened.');await renderPage();return;}
    if(action==='vote-item'){await api(`/trips/${el.dataset.trip}/itinerary/${id}/vote`,{method:'POST'});await renderPage();return;}
    if(action==='delete-item'){if(!confirm('Remove this itinerary suggestion?'))return;await api(`/trips/${el.dataset.trip}/itinerary/${id}`,{method:'DELETE'});toast('Suggestion removed.');await renderPage();return;}
    if(action==='create-poll'){pollModal(id);return;}
    if(action==='settlement-decision'){await api(`/trips/${el.dataset.trip}/settlements/${id}/decision`,{method:'POST',body:{decision:el.dataset.decision}});toast(el.dataset.decision==='received'?'Receipt confirmed.':el.dataset.decision==='paid'?'Settlement marked paid.':'Settlement dismissed.');await renderPage();return;}
    if(action==='close-poll'){if(!confirm('Close this poll and stop accepting votes?'))return;await api(`/trips/${el.dataset.trip}/polls/${el.dataset.poll}/close`,{method:'POST'});toast('Poll closed.');await renderPage();return;}
    if(action==='add-expense'){expenseModal(state.tripData);return;}
    if(action==='fetch-fx'){
      const form=el.closest('form');
      const currency=form?.elements.namedItem('currency')?.value||'INR';
      const result=await api(`/fx/reference?base=${encodeURIComponent(currency)}&quote_currency=INR`);
      const rate=form?.elements.namedItem('exchange_rate_to_inr');
      if(rate){rate.value=String(result.rate);rate.dataset.referenceValue=String(result.rate);}
      form.elements.namedItem('exchange_rate_source').value=result.source;
      form.elements.namedItem('exchange_rate_date').value=result.date||'';
      const note=form.querySelector('#fx-reference-note');
      if(note)note.textContent=`${result.source} dated ${result.date||'today'}: 1 ${result.base} = ${result.rate} INR. Use your actual receipt/card rate if different.`;
      return;
    }
    if(action==='settle-expense'){if(!confirm('Mark this recorded expense as settled? No payment will be sent.'))return;await api(`/trips/${el.dataset.trip}/expenses/${id}/settle`,{method:'POST'});toast('Expense marked settled.');await renderPage();return;}
    if(action==='open-destination'){state.selectedDestination=id;state.page='destination-detail';await renderPage();return;}
    if(action==='add-review'){reviewModal(id);return;}
    if(action==='save-destination'){state.dashboardData=await api('/dashboard');shortlistModal('destination',id);return;}
    if(action==='save-property'){state.dashboardData=await api('/dashboard');shortlistModal('property',id);return;}
    if(action==='open-property'){state.selectedProperty=Number(id);state.page='property-detail';await renderPage();return;}
    if(action==='contact-property'){const result=await api(`/properties/${id}/contact`,{method:'POST',body:{channel:el.dataset.channel}});if(!result.url){toast('This listing has no contact route.','error');return;}if(result.url.startsWith('https://'))window.open(result.url,'_blank','noopener,noreferrer');else if(result.url.startsWith('tel:'))window.location.href=result.url;toast(result.disclaimer);return;}
    if(action==='report'){reportModal(el.dataset.entity,id);return;}
    if(action==='prompt'){const input=$('#ai-message');if(input){input.value=el.dataset.prompt;input.focus();}return;}
    if(action==='save-ai-result'){await shortlistFromAI(el.dataset.type,id);return;}
    if(action==='create-trip-from-result'){await createTripModal();return;}
    if(action==='read-all'){await api('/notifications/read-all',{method:'POST'});toast('Notifications marked as read.');await renderPage();return;}
    if(action==='mark-read'){await api(`/notifications/${id}/read`,{method:'PATCH'});await renderPage();return;}
    if(action==='download-doc'){const response=await fetch(`${API}/documents/${id}/download`,{headers:{Authorization:`Bearer ${state.token}`}});if(!response.ok)throw new Error('Could not download this file.');const blob=await response.blob();const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=el.dataset.filename||'trip-document';a.click();URL.revokeObjectURL(a.href);return;}
    if(action==='save-offline'){if(await window.TripSyncOffline?.save(id,state.token,el.dataset.filename))toast('Encrypted copy saved on this device.');return;}
    if(action==='open-offline'){await window.TripSyncOffline?.open(id);return;}
    if(action==='delete-doc'){if(!confirm('Delete this document from the server? Any copies already downloaded by trip members cannot be recalled.'))return;await api(`/documents/${id}`,{method:'DELETE'});toast('Document deleted from TripSync.');await renderPage();return;}
    if(action==='open-partner'||action==='new-property'){state.page='partner';await renderPage();if(action==='new-property')propertyModal();return;}
    if(action==='open-admin'){state.page='admin';state.adminTab='overview';await renderPage();return;}
    if(action==='new-property'){propertyModal();return;}
    if(action==='partner-tab'){state.partnerTab=el.dataset.tab;await renderPage();return;}
    if(action==='admin-tab'){state.adminTab=el.dataset.tab;await renderPage();return;}
    if(action==='partner-edit-property'){state.partnerProfile=await api('/partners/me');propertyModal(id);return;}
    if(action==='new-offer'){offerModal(id);return;}
    if(action==='end-offer'){if(!confirm('End this offer now?'))return;await api(`/partner/offers/${id}`,{method:'DELETE'});toast('Offer ended.');await renderPage();return;}
    if(action==='partner-decision'){const decision=el.dataset.decision;if(decision==='rejected'&&!confirm('Reject this partner application?'))return;await api(`/admin/partners/${id}/decision`,{method:'POST',body:{decision}});toast(`Partner application ${decision}.`);await renderPage();return;}
    if(action==='property-decision'){const decision=el.dataset.decision;if(decision==='rejected'&&!confirm('Reject this listing?'))return;await api(`/admin/properties/${id}/decision`,{method:'POST',body:{decision}});toast(`Property ${decision}.`);await renderPage();return;}
    if(action==='review-decision'){await api(`/admin/reviews/${id}/decision`,{method:'POST',body:{decision:el.dataset.decision}});toast(`Review ${el.dataset.decision}.`);await renderPage();return;}
    if(action==='resolve-report'){await api(`/admin/reports/${id}/resolve`,{method:'POST',body:{status:el.dataset.status}});toast(`Report ${el.dataset.status}.`);await renderPage();return;}
    if(action==='change-account-role'){
      const options = [['','Choose a role'], ...['traveller','partner','admin'].filter(role=>role!==el.dataset.role).map(role=>[role,roleTitle(role)])];
      openModal('Change account role', el.dataset.email, modalForm('admin-role',
        `${field('New role','role','select',{required:true,options})}<input type="hidden" name="user_id" value="${esc(id)}">
        <p class="small-muted">Active sessions will be revoked. Grant administrator access only to an authorised operator.</p>`,
        'Apply role change', false));
      return;
    }
    if(action==='suspend-user'){if(!confirm('Suspend this account and revoke its active sessions?'))return;await api(`/admin/users/${id}`,{method:'PATCH',body:{suspended:true}});toast('Account suspended and active sessions revoked.');await renderPage();return;}
    if(action==='password-reset'){openModal('Reset your password','A reset message is sent when email delivery is configured. In development, the one-time token is shown here.',modalForm('reset-request',field('Account email','email','email',{required:true,maxLen:320,value:$('#auth-email')?.value||''}),'Request reset',true));return;}
    if(action==='copy-invite'){await navigator.clipboard.writeText($('#invite-link')?.value||'');toast('Invitation link copied.');return;}
    if(action==='copy-url'){await navigator.clipboard.writeText(`${location.origin}${el.dataset.url}`);toast('Trip invitation link copied.');return;}
    if(action==='open-more'){const items=visibleMenuItems().filter(x=>!x.primary).concat([{id:'partner',name:'Partner portal / apply',icon:'building'},{id:'about',name:'About TripSync',icon:'compass'},{id:'privacy',name:'Privacy',icon:'shield'},{id:'terms',name:'Terms',icon:'file'}]);openModal('More TripSync pages','Jump to another workspace area.',`<div class="nav-stack">${items.map(x=>`<button class="nav-link" data-page="${x.id}">${icon(x.icon,16)}<span class="nav-text" style="display:block">${esc(x.name)}</span></button>`).join('')}${state.user?.role==='admin'?`<button class="nav-link" data-page="admin">${icon('shield',16)}<span class="nav-text" style="display:block">Admin console</span></button>`:''}</div>`);return;}
    if(action==='test-legacy-acl'){const out=$('#legacy-acl-output');const res=await api('/legacy/availability?property_ref=PROP-MNR-101&start_date=2026-12-20');if(out){out.style.display='block';out.textContent=JSON.stringify(res,null,2);}toast('Legacy Java Adapter (ACL) response received.');return;}
    if(action==='toggle-sse-stream'){await toggleOpsStream();return;}
    if(action==='refresh-page'){await renderPage();return;}
  }catch(err){toast(err.message,'error');}
}
async function shortlistFromAI(kind,id){state.dashboardData=await api('/dashboard');shortlistModal(kind,id);}

async function submitModalUtility(type,form){const fd=new FormData(form);const value=n=>String(fd.get(n)||'').trim();if(type==='extend-deadline'){await api(`/trips/${value('trip_id')}/extend-deadline`,{method:'POST',body:{deadline:value('deadline')}});closeModal();toast('Response deadline extended.');await renderPage();return true;}if(type==='drop-trip'){await api(`/trips/${value('trip_id')}/drop`,{method:'POST',body:{reason:value('reason')}});closeModal();toast('TripSync plan dropped. External reservations were not changed.');await renderPage();return true;}return false;}

document.addEventListener('click',handleClick);
window.TripSyncKeyboard?.attach(document);
document.addEventListener('submit',async event=>{const form=event.target.closest('form[data-form]');if(!form)return;if(form.dataset.submitting==='true'){event.preventDefault();return;}if(['extend-deadline','drop-trip'].includes(form.dataset.form)){event.preventDefault();const button=form.querySelector('[type=submit]');form.dataset.submitting='true';try{if(button)button.disabled=true;await submitModalUtility(form.dataset.form,form);}catch(err){form.dataset.submitting='false';toast(err.message,'error');if(button)button.disabled=false;}return;}submitForm(event);});
document.addEventListener('input',event=>{if(event.target.id==='trip-search'){state.tripSearch=event.target.value;const at=event.target.selectionStart;const list=$('#trip-list');if(list){api('/trips').then(trips=>{const filtered=trips.filter(t=>`${t.name} ${t.destination}`.toLowerCase().includes(state.tripSearch.toLowerCase()));list.innerHTML=filtered.length?filtered.map(tripRow).join(''):empty('No trips match that search','Try another name or create a new plan.','create-trip','Create a trip','plane');}).catch(err=>toast(err.message,'error'));}}
  if(event.target.id==='f-exchange_rate_to_inr'&&event.target.dataset.referenceValue&&event.target.value!==event.target.dataset.referenceValue){const form=event.target.closest('form');form?.elements.namedItem('exchange_rate_source')&&(form.elements.namedItem('exchange_rate_source').value='manual receipt');form?.elements.namedItem('exchange_rate_date')&&(form.elements.namedItem('exchange_rate_date').value='');delete event.target.dataset.referenceValue;const note=form?.querySelector('#fx-reference-note');if(note)note.textContent='Rate changed manually. Receipt/card conversions can differ from the reference quote.';}
  if(event.target.id==='destination-search'){state.destinationQuery=event.target.value;clearTimeout(window.__destTimer);window.__destTimer=setTimeout(async()=>{try{const rows=await api(`/destinations?q=${encodeURIComponent(state.destinationQuery)}&category=${encodeURIComponent(state.destinationFilter)}`);const container=$('.destination-grid');if(container)container.innerHTML=rows.map(destinationCard).join('')||empty('No places in this search','Try a broader destination or category.','','','map');}catch(err){toast(err.message,'error');}},220);}
});
document.addEventListener('change',async event=>{if(event.target.id==='destination-category'){state.destinationFilter=event.target.value;try{const rows=await api(`/destinations?q=${encodeURIComponent(state.destinationQuery||'')}&category=${encodeURIComponent(state.destinationFilter)}`);const container=$('.destination-grid');if(container)container.innerHTML=rows.map(destinationCard).join('')||empty('No places in this search','Try a broader destination or category.','','','map');}catch(err){toast(err.message,'error');}}
  if(event.target.id==='f-currency'){const form=event.target.closest('form');const rate=form?.elements.namedItem('exchange_rate_to_inr');if(rate){rate.value=event.target.value==='INR'?'1':'';delete rate.dataset.referenceValue;}form?.elements.namedItem('exchange_rate_source')&&(form.elements.namedItem('exchange_rate_source').value=event.target.value==='INR'?'identity conversion':'manual receipt');form?.elements.namedItem('exchange_rate_date')&&(form.elements.namedItem('exchange_rate_date').value='');const note=form?.querySelector('#fx-reference-note');if(note)note.textContent=event.target.value==='INR'?'INR uses an identity rate of 1.':'Reference only; use your receipt/card conversion when available.';}
  if(event.target.id==='trip-status-filter'){const status=event.target.value;api('/trips').then(trips=>{const rows=trips.filter(t=>(status==='all'||t.status===status)&&`${t.name} ${t.destination}`.toLowerCase().includes(state.tripSearch.toLowerCase()));$('#trip-list').innerHTML=rows.map(tripRow).join('')||empty('No trips in that status','Try a different status filter.','','','plane');}).catch(err=>toast(err.message,'error'));}
});
window.addEventListener('popstate',()=>{if(!state.user){if(location.pathname.startsWith('/invite/'))renderAuth();else if(!$('.travel-landing'))renderLanding();return;}const path=location.pathname.replace(/^\//,'');const valid=menuItems.some(x=>x.id===path)||['admin','partner','about','privacy','terms'].includes(path);state.page=valid?path:'home';renderPage();});

start();
