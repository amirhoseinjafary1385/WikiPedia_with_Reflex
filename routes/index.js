const express = require('express');
const router = express.Router(); 
const ScrapRouter = require('./scrape');

router.get('/health');
console.log("Running Server on Port: 3000");
