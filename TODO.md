* Merge the two json files into one
* Switch over to getting links from civic-scraper rather than RSS
* Make more portable using functions
* Save output to logfile for headless operation 
* Have time/attempt limit for each errored link, write to above logfile when a link is removed
* Implement exponential backoff for errored links and TooManyRequests