import amqp, { type ChannelModel, type ConfirmChannel } from 'amqplib';
import { config, WORK, DLQ } from './config.js';
import { log } from './http.js';

export type Broker = { connection: ChannelModel; channel: ConfirmChannel; alive: boolean };
export async function connectBroker(): Promise<Broker> {
  const connection = await amqp.connect(config.amqpUrl, { timeout: 5000 });
  const broker = { connection, channel: undefined as unknown as ConfirmChannel, alive: true };
  connection.on('error', err => log.warn({ err }, 'broker connection error'));
  connection.on('close', () => { broker.alive = false; });
  try {
    broker.channel = await connection.createConfirmChannel();
    broker.channel.on('error', err => log.warn({ err }, 'broker channel error'));
    broker.channel.on('close', () => { broker.alive = false; });
    // DB budgets processing and delayed contention separately. Park contention on exhaustion.
    await broker.channel.assertQueue(WORK, { durable: true, arguments: { 'x-queue-type': 'quorum', 'x-delivery-limit': -1 } });
    await broker.channel.assertQueue(DLQ, { durable: true, arguments: { 'x-queue-type': 'quorum' } });
    return broker;
  } catch (err) { await connection.close().catch(() => {}); throw err; }
}
export async function publish(broker: Broker, queue: string, payload: unknown, eventKey: string, correlationId: string) {
  await new Promise<void>((resolve, reject) => {
    let returned = false;
    const onReturn = () => { returned = true; };
    broker.channel.on('return', onReturn);
    const timer = setTimeout(() => {
      broker.channel.off('return', onReturn);
      void broker.connection.close().catch(() => {});
      reject(new Error('Publisher confirm timeout'));
    }, 5000);
    broker.channel.sendToQueue(queue, Buffer.from(JSON.stringify(payload)), {
      persistent: true, mandatory: true, contentType: 'application/json',
      messageId: eventKey, correlationId,
    }, err => {
      clearTimeout(timer);
      broker.channel.off('return', onReturn);
      if (err || returned) reject(err ?? new Error('Unroutable message'));
      else resolve();
    });
  });
}
