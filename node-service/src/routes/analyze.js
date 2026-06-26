'use strict';

const express = require('express');
const { validateRequest } = require('../core/validate');
const { analyze } = require('../core/pipeline');
const { log } = require('../util/logger');

const router = express.Router();

router.post('/analyze-ticket', async (req, res) => {
  try {
    const v = validateRequest(req.body);
    if (!v.ok) {
      return res.status(v.status).json({ error: v.message });
    }
    const result = await analyze(req.body);
    log('analyzed', { ticket_id_present: true, case_type: result.case_type, severity: result.severity });
    return res.status(200).json(result);
  } catch (err) {
    // Never leak stack traces / secrets.
    log('analyze_error', { name: err && err.name });
    return res.status(500).json({ error: 'Internal error while analyzing the ticket.' });
  }
});

module.exports = router;
