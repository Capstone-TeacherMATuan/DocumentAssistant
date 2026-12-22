import { randomBytes, scrypt as derive, timingSafeEqual, createHash } from 'node:crypto';
export const secret = () => randomBytes(32).toString('base64url');
export const digest = (s:string) => createHash('sha256').update(s).digest('hex');
const scrypt=(password:string,salt:Buffer)=>new Promise<Buffer>((resolve,reject)=>derive(password,salt,64,{N:131072,r:8,p:1,maxmem:256*1024*1024},(e,key)=>e?reject(e):resolve(key)));
export async function hashPassword(password:string){const salt=randomBytes(16);return 'scrypt$131072$'+salt.toString('hex')+'$'+(await scrypt(password,salt)).toString('hex');}
export async function verifyPassword(password:string,encoded:string){const parts=encoded.split('$');if(parts.length!==4||parts[0]!=='scrypt'||parts[1]!=='131072')return false;const expected=Buffer.from(parts[3]!,'hex');if(expected.length!==64)return false;return timingSafeEqual(await scrypt(password,Buffer.from(parts[2]!,'hex')),expected);}
export type Role='admin'|'member'|'viewer';
export function can(role:Role,action:string,own=true){if(action==='read')return true;if(role==='admin')return true;return role==='member'&&['create','manage-own'].includes(action)&&own;}
