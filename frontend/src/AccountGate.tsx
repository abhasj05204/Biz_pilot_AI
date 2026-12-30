import {useEffect,useState,type ReactNode} from 'react';
import {ArrowLeft,ArrowRight,ShieldCheck} from 'lucide-react';
import {apiFetch,post,setSession} from './api';
import {ThemeToggle} from './Theme';
import BrandedLoader from './BrandedLoader';
export default function AccountGate({children}:{children:ReactNode}){
 const [mode,setMode]=useState<boolean|null>(null),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[register,setRegister]=useState(()=>new URLSearchParams(location.search).has('register')),[account,setAccount]=useState<string|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[retry,setRetry]=useState(0),[onboard,setOnboard]=useState(false),[registeredEmail,setRegisteredEmail]=useState<string|null>(null),[success,setSuccess]=useState('');
 useEffect(()=>{let active=true;setError('');apiFetch('/api/v1/auth/mode').then(async r=>{if(!r.ok)throw Error('Cannot determine account mode');const data=await r.json();if(typeof data.required!=='boolean')throw Error('Invalid account mode');if(active)setMode(data.required);}).catch(()=>{if(active)setError('Backend unavailable. Start the API and try again.');});return()=>{active=false;};},[retry]);
 function showAuthMode(signup:boolean){
  const url=new URL(location.href);
  if(signup)url.searchParams.set('register','1');else url.searchParams.delete('register');
  history.replaceState(history.state,'',url);
  setRegister(signup);
 }
 function clear(){showAuthMode(false);setSession(null);setAccount(null);setPassword('');setOnboard(false);setRegisteredEmail(null);setSuccess('');}
 if(mode===null)return <main className="entry-loading"><a className="bp-wordmark" href="/">BizPilot<span> AI</span></a>{error?<div className="glass-panel auth-error" role="alert"><h1>Workspace unavailable</h1><p>{error}</p><button type="button" onClick={()=>setRetry(r=>r+1)}>Retry connection</button><a href="/">Return to website</a></div>:<BrandedLoader kind="cinematic" label="Connecting to workspace"/>}</main>;
 if(!mode)return <>{children}</>;
 if(account&&onboard)return <main className="onboarding"><a className="bp-wordmark" href="/">BizPilot<span> AI</span></a><section className="glass-panel"><h1>Your co-pilot is ready.</h1><p>Start a project with your offer, customers and geography. Confirm only the assumptions you know, and save snapshots as you refine your plan.</p><button className="bp-cta" type="button" onClick={()=>setOnboard(false)}>Open workspace <ArrowRight/></button></section></main>;
 if(account)return <><div className="account-bar"><span>Signed in as {account}</span><button disabled={busy} onClick={async()=>{setBusy(true);try{const r=await apiFetch('/api/v1/auth/logout',{method:'POST'});if(!r.ok)throw Error('Logout failed');}catch{setError('Local session cleared; server revocation could not be confirmed.');}finally{clear();setBusy(false);}}}>Log out</button></div>{children}</>;
 return <main className="welcome bp-auth"><div className="auth-top"><a className="bp-wordmark" href="/">BizPilot<span> AI</span></a><ThemeToggle/></div><div className="intro"><a href="/" className="back-link"><ArrowLeft size={16}/> Back to website</a><div className="auth-sculpture" aria-hidden="true"><div className="fallback-orb"/><div className="fallback-ribbon r-one"/><div className="fallback-ribbon r-two"/></div><h2>See the next move<br/><em>more clearly.</em></h2><p>Find your first buyers, compare business models and test financial assumptions before making a decision.</p><div className="auth-note"><ShieldCheck size={18}/> Your account keeps your business projects separate.</div></div><section className="account-form glass-panel"><h1>{register?'Create account':'Sign in'}</h1><p>{register?'Start your business workspace.':'Welcome back to your workspace.'}</p><form key={register?'register':'login'} onSubmit={async e=>{e.preventDefault();setBusy(true);setError('');try{if(register){
   const created=await post<{email:string}>('auth/register',{email,password});
   setSession(null);setAccount(null);setOnboard(false);
   setRegisteredEmail(created.email);setEmail(created.email);setPassword('');
   showAuthMode(false);setSuccess('Account created successfully. Please sign in to continue.');
   return;
  }
  const t=await post<{access_token:string}>('auth/login',{email,password});
  setSession(t.access_token,()=>{clear();setError('Session expired. Sign in again.');});
  const r=await apiFetch('/api/v1/auth/me');if(!r.ok)throw Error('Account verification failed');
  const user=await r.json();setAccount(user.email);setOnboard(registeredEmail===user.email);setRegisteredEmail(null);setPassword('');setSuccess('');
 }catch(e){setSession(null);setAccount(null);setPassword('');setOnboard(false);setError(e instanceof Error?e.message:'Authentication failed');}finally{setBusy(false);}}}><label>Email<input type="email" autoComplete="email" required maxLength={254} value={email} disabled={busy} onChange={e=>setEmail(e.target.value)}/></label><label>Password<input type="password" autoComplete={register?'new-password':'current-password'} required minLength={12} maxLength={128} value={password} disabled={busy} onChange={e=>setPassword(e.target.value)}/></label><button className="bp-cta" disabled={busy}>{register?'Create account':'Sign in'}</button></form>{busy&&<BrandedLoader kind="cinematic" label={register?'Creating your account':'Signing in'} compact/>}{success&&<p role="status" className="note">{success}</p>}{error&&<p role="alert" className="error">{error}</p>}<button className="auth-switch" disabled={busy} onClick={()=>{showAuthMode(!register);setError('');setSuccess('');setPassword('');}}>{register?'Already registered? Sign in':'Create an account'}</button><p className="note">Session is kept in memory. Reloading requires sign-in.</p></section></main>;
}
