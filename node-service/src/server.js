'use strict';

require('dotenv').config();
const express = require('express');
const healthRouter = require('./routes/health');
const analyzeRouter = require('./routes/analyze');
const { log } = require('./util/logger');

function createApp() {
  const app = express();

  // Bounded JSON body; malformed JSON is caught by the error handler below.
  app.use(express.json({ limit: '256kb' }));

  app.use(healthRouter);
  app.use(analyzeRouter);

  // 404 for anything else.
  app.use((_req, res) => res.status(404).json({ error: 'Not found.' }));

  // Centralized error handler. Malformed JSON (SyntaxError from body-parser) -> 400.
  // eslint-disable-next-line no-unused-vars
  app.use((err, _req, res, _next) => {
    if (err && (err.type === 'entity.parse.failed' || err instanceof SyntaxError)) {
      return res.status(400).json({ error: 'Malformed JSON body.' });
    }
    log('unhandled_error', { name: err && err.name });
    return res.status(500).json({ error: 'Internal error.' });
  });

  return app;
}

// Only start a listener when run directly (tests import createApp instead).
if (require.main === module) {
  const app = createApp();
  const port = Number(process.env.PORT) || 8000;
  const host = process.env.HOST || '0.0.0.0';
  app.listen(port, host, () => {
    log('server_started', { port, host });
  });
}

module.exports = { createApp };
