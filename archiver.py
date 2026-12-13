# these may be added as function inputs so that they can be specified when importing
oldfile = '/srv/Code/old links.json'
errorfile = '/srv/Code/errored links.json'
rsslink = 'https://alprradar.com/calendar/feed/'
useragent = "ALPR-Radar-Agenda-archiver/v13"
auth = True # credentials can be supplied via environment variables, see savepagenow documentation for more info
archiverate = 120 # how long to wait between archive requests, in seconds
max_backoff = 1200 # maximum time sleeping in seconds before giving up and raising an exception
pollrate = 600 # how often to poll the RSS feed
#tmr_increment = 240 # starting value of how long to wait after getting TooManyRequests before trying again (in seconds)

import feedparser # rss
import os # expanding path to support shorthand
import json # saving/retrieving list of links to/from disk
from time import sleep
import savepagenow, savepagenow.exceptions # archival
# I use python-backoff, but the original should also work
import backoff # exponential backoff
import requests.exceptions # savepagenow occasionally raises some of these

oldfile = os.path.expanduser(oldfile)
errorfile = os.path.expanduser(errorfile)

def backoff_logger(details):
    global slepttime
    # round to the nearest two decimals to make it prettier
    print(f'Received response {type(details['exception']).__name__} from archive.org, will try again in {round(details['wait'], 2)} seconds.')
    slepttime += details['wait']

# commented out for now until I find a better solution
# copy of backoff_logger specifically for TooManyRequests, could probably be merged if needed
#def tmr_handler(details):
#    global slepttime
#    global first_backoff_flag
#    # first_backoff_flag workaround required as backoff always starts at 1 second regardless of what the base rate is set to
#    # after the first backoff it then "starts" with the base rate
#    if first_backoff_flag:
#        print(f'Received response TooManyRequests from archive.org, will try again in {round((details['wait'] + tmr_increment - 1), 2)} seconds.')
#        sleep(tmr_increment - 1)
#        first_backoff_flag = False
#        slepttime += (tmr_increment - 1)
#    else:
#        print(f'Received response TooManyRequests from archive.org, will try again in {round(details['wait'], 2)} seconds.')
#    slepttime += details['wait']

def exception_handler(details): # function must accept dict arg even if not used
    # write to file to try again later
    # this fails instead of running all remaining links as it is less likely to be a file-specific problem due to removing http-520s
    # this does not discriminate by age, this file may have to be emptied of unarchivable links from time to time until I code something to do it automatically
    writejson(errorfile, remaininglinks)

    # this could probably be put in a try-finally block encompassing the whole script instead of duplicated here
    writejson(oldfile, incominglinks)

    # exception will be raised after this function finishes

# this does not include UnknownError as that is caught separately
# this is definitely an inefficient way to do this but `savepagenow.exceptions` cannot be directly used as a tuple of exceptions in backoff like `Exception` can
spn_exceptions = (savepagenow.exceptions.BadGateway,
                  savepagenow.exceptions.BlockedByRobots, requests.exceptions.ReadTimeout,
                  savepagenow.exceptions.Forbidden,       savepagenow.exceptions.Unauthorized)

@backoff.on_exception(backoff.expo,
                      spn_exceptions,
                      max_time=max_backoff,
                      base=archiverate,
                      on_giveup=exception_handler,
                      on_backoff=backoff_logger)

# commented out for now until I find a better solution
# archive.org does not give a Retry-After header for TooManyRequests so I just use backoff
#@backoff.on_exception(backoff.expo,
#                      savepagenow.exceptions.TooManyRequests,
#                      max_time=max_backoff,
#                      base=tmr_increment * 2, # 2x-ed as this will actually be the second backoff, see tmr_handler function
#                      on_giveup=exception_handler,
#                      on_backoff=tmr_handler)

def archivelink(link, useragent, auth):
    try:
        if auth:
            savepagenow.capture_or_cache(link, user_agent=useragent, authenticate=True)
        else:
            savepagenow.capture_or_cache(link, user_agent=useragent)
    except savepagenow.exceptions.UnknownError:
        print(f'Archival failed! Archive.org was blocked by Cloudflare.')
        # TODO: write links to file, not for re-archival but instead to see which domains block archive.org's crawler

def readjson(filepath):
    try:
        with open(filepath, mode='r') as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError): # empty file
        return list()

def writejson(filepath, listobj):
    with open(filepath, mode='w') as file:
        json.dump(listobj, file)

def getrss(feedlink):
    rss = feedparser.parse(feedlink)

    # there's probably a more direct way of doing this but I don't know it
    links = list()
    for entry in rss.entries:
        links.append(entry.link)
    return links

def archivelinklist(incominglinks):
    global first_backoff_flag
    global remaininglinks # needed for exception handler
    global slepttime # don't sleep on rss unnecessarily

    oldlinks = readjson(oldfile)
    existinglinks = readjson(errorfile)

    # converting to sets now instead of starting with them as JSON doesn't support sets
    # get new links and add links that had previously failed to archive for any reason
    newlinks = set(incominglinks).difference(set(oldlinks)) | set(existinglinks)
    totalcount = len(newlinks)
    count = 1 # cosmetic count
    if newlinks:
        print(f'Number of agendas to be archived: {totalcount}')
    else:
        print('No agendas need to be archived.')

    # archive links, writing down any failed ones for next time
    # technically do not need to define a new variable here but I did so to make its function clearer
    # converted to list so that it can be written to file later if need be
    remaininglinks = list(newlinks.copy()) 
    for link in newlinks:
        print(f'Archiving {link} ({count}/{totalcount})')
        first_backoff_flag = True # workaround, see tmr_handler function
        archivelink(link, useragent, auth)
        remaininglinks.remove(link)
        # archive.org limits anonymous requests to 3 captures / minute
        # if we're not at the end, rate limit
        if count != totalcount:
            print(f'Waiting {archiverate} seconds before sending next archive request.')
            sleep(archiverate)
            slepttime += archiverate
        count += 1

    # note that this includes all links, including errored ones
    # this also happens to remove any stale links not present in the RSS feed
    writejson(oldfile, incominglinks)

# simple loop to periodically check for updates
if __name__ == "__main__":
    while True:
        incominglinks = getrss(rsslink)

        slepttime = 0
        archivelinklist(incominglinks)

        # skip/reduce rss polling sleep time if we have already slept
        # I had a fancy calculation here but I realized it wouldn't work for backoff so I switched to the dumb count-the-sleep-times way
        if slepttime >= pollrate:
            print(f'At least {pollrate} seconds have already passed, polling RSS feed again.')
        elif slepttime > 0:
            print(f'{slepttime}/{pollrate} seconds have already passed, sleeping {pollrate - slepttime} seconds.')
            sleep(pollrate - slepttime)
        else: # will occur if there are no new agendas
            print(f'Waiting {pollrate} seconds before polling RSS feed again.')
            sleep(pollrate)