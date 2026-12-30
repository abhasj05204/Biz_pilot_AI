export type LoaderKind='glass'|'metal'|'cinematic';
export default function BrandedLoader({kind='glass',label='Loading workspace',compact=false,decorative=false}:{kind?:LoaderKind;label?:string;compact?:boolean;decorative?:boolean}){
 return <div className={'bp-loader bp-loader-'+kind+(compact?' bp-loader-compact':'')} role={decorative?undefined:"status"} aria-hidden={decorative||undefined} aria-label={decorative?undefined:label} data-loader={kind}>
  <div className="bp-loader-word" aria-hidden="true">{['B','I','Z','P','I','L','O','T','AI'].map((s,i)=><span key={i} style={{animationDelay:(i*(decorative?75:60))+'ms'}}>{s}</span>)}</div><span className="bp-loader-label">{label}</span>
 </div>;
}
