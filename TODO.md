* Switch over to getting links from civic-scraper rather than RSS
* * Split script into separate link collector and archiver scripts,
* * Set up cron to run link collector frequently but run archiver according to exponential backoff
* Make more portable using functions
* Save output to logfile for headless operation 
* Have time/attempt limit for each errored link, write to above logfile when a link is removed
* Make in-program RSS polling toggleable