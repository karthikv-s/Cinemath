/* CineMatch Service Worker — Background Web Push & PWA Support */

self.addEventListener('install', (event) => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('push', (event) => {
  let payload = {
    title: 'CineMatch',
    body: 'You have a new message!',
    url: '/',
    sender: ''
  };
  try {
    if (event.data) {
      payload = Object.assign(payload, event.data.json());
    }
  } catch (e) {
    if (event.data) {
      payload.body = event.data.text();
    }
  }

  const options = {
    body: payload.body,
    icon: '/static/icon.svg',
    badge: '/static/icon.svg',
    tag: payload.sender ? `cinematch-dm-${payload.sender}` : 'cinematch-dm',
    renotify: true,
    data: { url: payload.url || '/', sender: payload.sender || '' }
  };

  event.waitUntil(
    self.registration.showNotification(payload.title || 'CineMatch', options)
  );
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const targetUrl = (event.notification.data && event.notification.data.url) || '/';

  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientList) => {
      for (const client of clientList) {
        if ('focus' in client) {
          client.focus();
          client.postMessage({
            type: 'OPEN_CHAT',
            sender: event.notification.data && event.notification.data.sender
          });
          return;
        }
      }
      if (self.clients.openWindow) {
        return self.clients.openWindow(targetUrl);
      }
    })
  );
});
