import {randomUUID} from 'node:crypto';
import {pool} from '../db.js';
import {hashPassword} from './security.js';
import {transaction} from './store.js';
const password=process.env.C02_FIXTURE_PASSWORD;
if(!password||password.length<16)throw new Error('Supply a temporary C02_FIXTURE_PASSWORD of at least 16 characters; never commit it');
const ids={tenantA:randomUUID(),tenantB:randomUUID(),adminA:randomUUID(),memberA:randomUUID(),adminB:randomUUID()};
await transaction(async c=>{
 if((await c.query('SELECT count(*)::int AS n FROM c02_users')).rows[0].n!==0)throw new Error('Refuse to overwrite existing identity fixtures');
 await c.query('INSERT INTO c02_tenants(id,name) VALUES ($1,$2),($3,$4)',[ids.tenantA,'Tenant A',ids.tenantB,'Tenant B']);
 for(const [id,email] of [[ids.adminA,'admin-a@example.test'],[ids.memberA,'member-a@example.test'],[ids.adminB,'admin-b@example.test']])await c.query('INSERT INTO c02_users(id,email,password_hash) VALUES ($1,$2,$3)',[id,email,await hashPassword(password!)]);
 await c.query("INSERT INTO c02_memberships(tenant_id,user_id,role) VALUES ($1,$2,'admin'),($1,$3,'member'),($4,$5,'admin')",[ids.tenantA,ids.adminA,ids.memberA,ids.tenantB,ids.adminB]);
});console.log(JSON.stringify({fixtures:ids,tenants:2,primaryUsers:3}));await pool.end();
