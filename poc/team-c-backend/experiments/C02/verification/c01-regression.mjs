// Run the unchanged C01 verification sequence with a fresh evidence ID.
process.env.C01_RUN_ID=process.env.C01_RUN_ID??'20261222-c02-regression-104837';
await import('../../C01/verification/run.mjs');
