'use strict';

const express = require('express');

const router = express.Router();

// Liveness/readiness. Must answer fast and never block on LLM warmup.
router.get('/health', (_req, res) => {
  res.status(200).json({ status: 'ok' });
});

module.exports = router;
