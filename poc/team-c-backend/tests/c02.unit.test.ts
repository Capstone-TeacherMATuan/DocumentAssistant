import {describe,it,expect} from 'vitest';
import {hashPassword,verifyPassword,digest,secret,can} from '../src/c02/security.js';
describe('C02 local identity primitives',()=>{
 it('uses independent scrypt salts and verifies only the correct password',async()=>{const p=secret(),a=await hashPassword(p),b=await hashPassword(p);expect(a).not.toBe(b);expect(a).not.toContain(p);expect(await verifyPassword(p,a)).toBe(true);expect(await verifyPassword('incorrect',a)).toBe(false);});
 it('generates high-entropy opaque token values and stable DB lookup digests',()=>{const a=secret(),b=secret();expect(a).toHaveLength(43);expect(a).not.toBe(b);expect(digest(a)).toHaveLength(64);expect(digest(a)).not.toContain(a);});
 it('denies member administration and viewer writes; members only manage own resources',()=>{expect(can('member','roles')).toBe(false);expect(can('viewer','create')).toBe(false);expect(can('member','manage-own',false)).toBe(false);expect(can('admin','roles')).toBe(true);expect(can('member','create')).toBe(true);expect(can('viewer','read')).toBe(true);});
});
