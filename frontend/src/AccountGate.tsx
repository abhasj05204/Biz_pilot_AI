import {useEffect,useId,useRef,useState,type ReactNode} from 'react';
import {ArrowLeft,ArrowRight,ShieldCheck,Eye,EyeOff,MailCheck,KeyRound,X} from 'lucide-react';
import {apiFetch,post,setSession} from './api';
import {ThemeToggle} from './Theme';
import BrandedLoader from './BrandedLoader';
import {usePageTransition} from './PageTransition';
import './accountSecurity.css';

type Provider='google'|'apple';
type Caps={google:boolean;apple:boolean;email:boolean;require_verified_email:boolean};
type AccountInfo={email:string;email_verified:boolean;display_name:string|null;providers:string[];has_password:boolean};
type FormMode='login'|'register'|'forgot'|'reset'|'verify'|'resend';
const disabledCaps:Caps={google:false,apple:false,email:false,require_verified_email:false};
const oauthErrors:Record<string,string>={cancelled:'Sign-in was cancelled. Try again when ready.',invalid:'The sign-in request expired or no longer matches this browser. Try again.',failed:'The sign-in provider could not be verified. Please try again.',conflict:'This sign-in identity cannot be linked automatically. Sign in to your original account, then explicitly link a provider using the same verified email.',unverified:'The provider did not supply a verified email. Use another sign-in method.',unavailable:'This sign-in provider is not configured.'};

function PasswordField({value,onChange,disabled,newPassword=false,label='Password'}:{value:string;onChange:(v:string)=>void;disabled:boolean;newPassword?:boolean;label?:string}){
 const id=useId(),[visible,setVisible]=useState(false);
 return <div className="bp-password"><label htmlFor={id}>{label}</label><div className="bp-password-input"><input id={id} type={visible?'text':'password'} autoComplete={newPassword?'new-password':'current-password'} required minLength={12} maxLength={128} value={value} disabled={disabled} onChange={e=>onChange(e.target.value)}/><button type="button" className="bp-password-eye" aria-label={visible?'Mask characters':'Reveal characters'} aria-pressed={visible} title={visible?'Hide password':'Show password'} disabled={disabled} onClick={()=>setVisible(v=>!v)}>{visible?<EyeOff size={19}/>:<Eye size={19}/>}</button></div></div>;
}

function ProviderMark({provider}:{provider:Provider}){
 if(provider==='google')return <svg width="20" height="20" viewBox="0 0 48 48" aria-hidden="true"><path fill="#4285F4" d="M43.6 24.5c0-1.4-.1-2.8-.4-4.1H24v7.8h11a9.5 9.5 0 0 1-4.1 6.2v5.1h6.6c3.9-3.6 6.1-8.8 6.1-15z"/><path fill="#34A853" d="M24 44c5.5 0 10.1-1.8 13.5-5l-6.6-5.1c-1.8 1.2-4.1 1.9-6.9 1.9-5.3 0-9.7-3.6-11.3-8.4H5.9v5.3A20 20 0 0 0 24 44z"/><path fill="#FBBC05" d="M12.7 27.4a12 12 0 0 1 0-6.8v-5.3H5.9a20 20 0 0 0 0 17.4l6.8-5.3z"/><path fill="#EA4335" d="M24 12.2c3 0 5.7 1 7.8 3.1l5.9-5.9A19.4 19.4 0 0 0 24 4 20 20 0 0 0 5.9 15.3l6.8 5.3c1.6-4.8 6-8.4 11.3-8.4z"/></svg>;
 return <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M17.05 20.28c-1 1-2.09.84-3.14.38-1.11-.47-2.13-.49-3.3 0-1.46.63-2.23.45-3.11-.38C2.37 15 3.13 6.96 8.96 6.68c1.42.08 2.41.79 3.24.85 1.24-.25 2.43-.99 3.76-.89 1.6.13 2.8.76 3.6 1.9-3.3 1.98-2.51 6.33.52 7.55-.6 1.48-1.36 2.95-3.03 4.19zM12.03 6.62C11.88 4.4 13.67 2.57 15.74 2.4c.29 2.56-2.32 4.47-3.71 4.22z"/></svg>;
}

export default function AccountGate({children}:{children:ReactNode}){
 const transition=usePageTransition();
 const fragment=useRef(new URLSearchParams(location.hash.slice(1)));
 const actionToken=useRef(fragment.current.get('reset')||fragment.current.get('verify')||'');
 const oauthResult=useRef(new URLSearchParams(location.search).get('oauth'));
 const [mode,setMode]=useState<boolean|null>(null),[caps,setCaps]=useState<Caps>(disabledCaps),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[confirmation,setConfirmation]=useState('');
 const [formMode,setFormMode]=useState<FormMode>(()=>fragment.current.has('reset')?'reset':fragment.current.has('verify')?'verify':new URLSearchParams(location.search).has('register')?'register':'login');
 const [account,setAccount]=useState<string|null>(null),[accountInfo,setAccountInfo]=useState<AccountInfo|null>(null),[showSecurity,setShowSecurity]=useState(false),[linkPassword,setLinkPassword]=useState('');
 const [error,setError]=useState(''),[busy,setBusy]=useState(false),[retry,setRetry]=useState(0),[onboard,setOnboard]=useState(false),[registeredEmail,setRegisteredEmail]=useState<string|null>(null),[success,setSuccess]=useState('');
 const oauthStarted=useRef(false);
 // A second email link in the same tab changes only the fragment. The
 // router does not remount this component, so consume the new link here.
 useEffect(()=>{
  function handleAccountLink(){
   const params=new URLSearchParams(location.hash.slice(1));
   const kind=params.has('reset')?'reset':params.has('verify')?'verify':null;
   if(!kind)return;
   const token=params.get(kind);
   const url=new URL(location.href);
   url.hash='';
   history.replaceState(history.state,'',url);
   if(account||busy||!token)return;
   actionToken.current=token;
   setFormMode(kind);
   setPassword('');setConfirmation('');setError('');setSuccess('');
  }
  window.addEventListener('hashchange',handleAccountLink);
  return ()=>window.removeEventListener('hashchange',handleAccountLink);
 },[account,busy]);
 const register=formMode==='register';
 useEffect(()=>{
  // Recovery credentials stay in memory; remove their fragment and OAuth status
  // from the current history entry before rendering the form.
  const url=new URL(location.href);
  if(actionToken.current)url.hash='';
  if(oauthResult.current)url.searchParams.delete('oauth');
  history.replaceState(history.state,'',url);
 },[]);
 useEffect(()=>{let active=true;setError('');apiFetch('/api/v1/auth/mode').then(async r=>{if(!r.ok)throw Error('Cannot determine account mode');const data=await r.json();if(typeof data.required!=='boolean')throw Error('Invalid account mode');if(active)setMode(data.required);if(data.required){const c=await apiFetch('/api/v1/auth/capabilities');if(c.ok&&active)setCaps(await c.json());}}).catch(()=>{if(active&&mode===null)setError('Backend unavailable. Start the API and try again.');});return()=>{active=false;};},[retry]);
 function showAuthMode(next:FormMode){
  if(next!==formMode&&(next==='login'||next==='register'))transition('cinematic',next==='login'?'Opening sign in':'Opening registration',2000);
  const url=new URL(location.href);
  if(next==='register')url.searchParams.set('register','1');else url.searchParams.delete('register');
  url.hash='';history.replaceState(history.state,'',url);
  setFormMode(next);
  setPassword('');setConfirmation('');setError('');setSuccess('');
 }
 function clear(){if(account)transition('cinematic','Opening sign in',2000);showAuthMode('login');setSession(null);setAccount(null);setAccountInfo(null);setOnboard(false);setRegisteredEmail(null);setShowSecurity(false);setLinkPassword('');actionToken.current='';}
 async function signIn(t:{access_token:string},newAccount=false){
  setSession(t.access_token,()=>{clear();setError('Session expired. Sign in again.');});
  const r=await apiFetch('/api/v1/auth/me');if(!r.ok)throw Error('Account verification failed');
  const user=await r.json();transition('cinematic','Opening your workspace',2000);setAccount(user.email);setAccountInfo(null);setOnboard(newAccount||registeredEmail===user.email);setRegisteredEmail(null);setPassword('');setSuccess('');
 }
 useEffect(()=>{
  if(mode!==true||oauthStarted.current||!oauthResult.current)return;
  oauthStarted.current=true;
  const result=oauthResult.current;oauthResult.current=null;
  if(result!=='complete'){setError(oauthErrors[result]||'Sign-in did not complete. Please try again.');return;}
  setBusy(true);
  post<{access_token:string}>('auth/oauth/exchange',{}).then(t=>signIn(t)).catch(e=>{setSession(null);setError(e instanceof Error?e.message:'Sign-in failed');}).finally(()=>setBusy(false));
 },[mode]);
 async function oauth(provider:Provider,link=false){
  setBusy(true);setError('');setSuccess('');
  try{
   const result=await post<{authorization_url:string}>('auth/oauth/'+provider+'/start',{link,...(linkPassword?{password:linkPassword}:{})});
   const url=new URL(result.authorization_url);
   if(url.protocol!=='https:'||url.hostname!==(provider==='google'?'accounts.google.com':'appleid.apple.com'))throw Error('Unexpected authorization provider');
   setLinkPassword('');location.assign(url.href);
  }catch(e){setError(e instanceof Error?e.message:'Sign-in provider unavailable');setBusy(false);}
 }
 async function submit(e:React.FormEvent){
  e.preventDefault();setBusy(true);setError('');setSuccess('');
  try{
   if(register){
    const created=await post<{email:string}>('auth/register',{email,password});
    setSession(null);setAccount(null);setOnboard(false);
    setRegisteredEmail(created.email);setEmail(created.email);showAuthMode('login');
    setSuccess('Account created successfully. Please sign in to continue.');
    return;
   }
   if(formMode==='forgot'||formMode==='resend'){
    const result=await post<{message:string}>('auth/'+(formMode==='forgot'?'forgot-password':'resend-verification'),{email});
    setSuccess(result.message);return;
   }
   if(formMode==='verify'){
    const result=await post<{message:string}>('auth/verify-email',{token:actionToken.current});
    actionToken.current='';showAuthMode('login');setSuccess(result.message);return;
   }
   if(formMode==='reset'){
    if(password!==confirmation)throw Error('Passwords do not match.');
    const result=await post<{message:string}>('auth/reset-password',{token:actionToken.current,password});
    actionToken.current='';showAuthMode('login');setSuccess(result.message);return;
   }
   await signIn(await post<{access_token:string}>('auth/login',{email,password}));
  }catch(e){setSession(null);setAccount(null);setPassword('');setConfirmation('');setOnboard(false);setError(e instanceof Error?e.message:'Authentication failed');}finally{setBusy(false);}
 }
 async function openSecurity(){
  setShowSecurity(true);setError('');setSuccess('');
  try{const res=await apiFetch('/api/v1/auth/account');if(!res.ok)throw Error('Account details unavailable');setAccountInfo(await res.json());}
  catch(e){setError(e instanceof Error?e.message:'Account details unavailable');}
 }
 function providers(link=false){
  return <div className="bp-socials">
   {(['google','apple'] as Provider[]).map(provider=><button key={provider} type="button" className={'bp-social bp-'+provider} disabled={busy||!caps[provider]||(link&&!!accountInfo?.providers.includes(provider))} onClick={()=>oauth(provider,link)}><ProviderMark provider={provider}/><span>{link?(accountInfo?.providers.includes(provider)?'Linked: ':'Link '):'Sign in with '}{provider==='google'?'Google':'Apple'}</span></button>)}
   {(!caps.google||!caps.apple)&&<p className="note">Unavailable providers require server configuration.</p>}
  </div>;
 }
 if(mode===null)return <main className="entry-loading"><a className="bp-wordmark" href="/">BizPilot<span> AI</span></a>{error?<div className="glass-panel auth-error" role="alert"><h1>Workspace unavailable</h1><p>{error}</p><button type="button" onClick={()=>setRetry(r=>r+1)}>Retry connection</button><a href="/">Return to website</a></div>:<BrandedLoader kind="cinematic" label="Connecting to workspace"/>}</main>;
 if(!mode)return <>{children}</>;
 if(account&&onboard)return <main className="onboarding"><a className="bp-wordmark" href="/">BizPilot<span> AI</span></a><section className="glass-panel"><h1>Your co-pilot is ready.</h1><p>Start a project with your offer, customers and geography. Confirm only the assumptions you know, and save snapshots as you refine your plan.</p><button className="bp-cta" type="button" onClick={()=>{transition('glass','Opening your workspace');setOnboard(false);}}>Open workspace <ArrowRight/></button></section></main>;
 if(account)return <><div className="account-bar"><span>Signed in as {account}</span><button type="button" onClick={()=>showSecurity?setShowSecurity(false):void openSecurity()} aria-expanded={showSecurity}><ShieldCheck size={15}/> Account security</button><button disabled={busy} onClick={async()=>{setBusy(true);let problem='';try{const r=await apiFetch('/api/v1/auth/logout',{method:'POST'});if(!r.ok)throw Error('Logout failed');}catch{problem='Local session cleared; server revocation could not be confirmed.';}finally{clear();setError(problem);setBusy(false);}}}>Log out</button></div>
 {showSecurity&&<section className="bp-account-security glass-panel" aria-label="Account security"><button className="bp-security-close" type="button" onClick={()=>{setShowSecurity(false);setLinkPassword('');}} aria-label="Close account security"><X size={18}/></button><h2>Account security</h2><p>{accountInfo?.email_verified?'Email verified':'Email not yet verified'}</p>
 {!accountInfo?.email_verified&&<button disabled={busy||!caps.email} onClick={async()=>{setBusy(true);try{setSuccess((await post<{message:string}>('auth/resend-verification',{email:account})).message);}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setBusy(false);}}}>Resend verification</button>}
 <p>To link an additional provider, choose the same verified email address. Apple private relay may use a different email.</p>{accountInfo?.has_password&&(caps.google||caps.apple)&&<PasswordField label="Confirm current password" value={linkPassword} onChange={setLinkPassword} disabled={busy}/>}
 {providers(true)}{success&&<p role="status" className="note">{success}</p>}{error&&<p role="alert" className="error">{error}</p>}</section>}{children}</>;
 const recovery=formMode==='forgot'||formMode==='resend'||formMode==='reset'||formMode==='verify';
 const title=({login:'Sign in',register:'Create account',forgot:'Reset your password',resend:'Verify your email',reset:'Set new password',verify:'Verify your email'})[formMode];
 return <main className="welcome bp-auth"><div className="auth-top"><a className="bp-wordmark" href="/">BizPilot<span> AI</span></a><ThemeToggle/></div><div className="intro"><a href="/" className="back-link"><ArrowLeft size={16}/> Back to website</a><div className="auth-sculpture" aria-hidden="true"><div className="fallback-orb"/><div className="fallback-ribbon r-one"/><div className="fallback-ribbon r-two"/></div><h2>See the next move<br/><em>more clearly.</em></h2><p>Find your first buyers, compare business models and test financial assumptions before making a decision.</p><div className="auth-note"><ShieldCheck size={18}/> Your account keeps your business projects separate.</div></div>
 <section className="account-form glass-panel"><h1>{title}</h1><p>{register?'Start your business workspace.':recovery?(formMode==='verify'?'Confirm your email using your single-use link.':'Securely recover or verify access to your workspace.'):'Welcome back to your workspace.'}</p>
 <form key={formMode} onSubmit={submit}>
 {formMode!=='reset'&&formMode!=='verify'&&<label>Email<input type="email" autoComplete="email" required maxLength={254} value={email} disabled={busy} onChange={e=>setEmail(e.target.value)}/></label>}
 {['login','register','reset'].includes(formMode)&&<PasswordField value={password} onChange={setPassword} disabled={busy} newPassword={register||formMode==='reset'}/>}
 {formMode==='reset'&&<PasswordField label="Confirm new password" value={confirmation} onChange={setConfirmation} disabled={busy} newPassword/>}
 <button className="bp-cta" disabled={busy||((formMode==='forgot'||formMode==='resend')&&!caps.email)}>{formMode==='forgot'?'Send reset link':formMode==='resend'?'Send verification link':formMode==='verify'?'Verify email':formMode==='reset'?'Save new password':title}</button>
 </form>
 {formMode==='login'&&<div className="bp-recovery-actions"><button type="button" disabled={busy||!caps.email} onClick={()=>showAuthMode('forgot')}><KeyRound size={15}/> Forgot password?</button><button type="button" disabled={busy||!caps.email} onClick={()=>showAuthMode('resend')}><MailCheck size={15}/> Verify email</button></div>}
 {!recovery&&<><div className="bp-auth-divider"><span>or</span></div>{providers()}</>}
 {!caps.email&&formMode==='login'&&<p className="note">Email recovery is unavailable until delivery is configured.</p>}
 {busy&&<BrandedLoader kind="cinematic" label={register?'Creating your account':recovery?'Processing account request':'Signing in'} compact/>}{success&&<p role="status" className="note">{success}</p>}{error&&<p role="alert" className="error">{error}</p>}
 <button className="auth-switch" disabled={busy} onClick={()=>showAuthMode(recovery||register?'login':'register')}>{recovery?'Return to sign in':register?'Already registered? Sign in':'Create an account'}</button><p className="note">Session is kept in memory. Reloading requires sign-in.</p></section></main>;
}
