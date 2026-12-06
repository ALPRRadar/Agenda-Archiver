oldfile = '~/Code/old links.json'
pendingfile = '~/Code/pending links.json'
rsslink = 'https://alprradar.com/calendar/feed/'
useragent = "ALPR-Radar-Agenda-archiver/4.3"
auth = True
rate = 60 # how long to wait between archive requests, in seconds

import feedparser # rss
import os # not technically required
import json # saving/retrieving list of links to/from disk
from time import sleep
import savepagenow # page archival
import savepagenow.exceptions # exception handling

oldfile = os.path.expanduser(oldfile)
pendingfile = os.path.expanduser(pendingfile)
rss = feedparser.parse(rsslink)

def readjson(filepath):
    try:
        with open(filepath, mode='r') as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError): # empty file
        return list()

def writejson(filepath, listobj):
    with open(filepath, mode='w') as file:
        json.dump(listobj, file)

# there might be a more direct way of doing this but I don't know it
incominglinks = list()
for entry in rss.entries:
    incominglinks.append(entry.link)

oldlinks = readjson(oldfile)
existinglinks = readjson(pendingfile)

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
erroredlinks = []
error_counter = 0 # could be expanded in the future to handle other exceptions
for link in newlinks:
    print(f'Archiving {link} ({count}/{totalcount})')
    while True: # essentially a GOTO for running this again if TooManyRequests occurred
        try:
            if auth:
                savepagenow.capture_or_cache(link, user_agent=useragent, authenticate=True)
            else:
                savepagenow.capture_or_cache(link, user_agent=useragent)

        # TODO: implement exponential backoff for TooManyRequests, bad code dummied out until them
        #except savepagenow.exceptions.TooManyRequests:
        #    error_counter += 1
        #    print('TooManyRequests exception occurred, waiting and trying again.')
        #    sleep(60)
        #    if error_counter >= 5:
        #        raise # will be re-caught by below code
        #    else:
        #        continue

        # is this caused by archive.org getting blocked from accessing the agenda?
        # it happens consistently on specific links.
        except savepagenow.exceptions.UnknownError:
            erroredlinks.append(link)
            # TODO: in the future, notify user a different way when running headless
            print(f'Archival failed! Archive.org returned HTTP 520 (UnknownError)')

        count += 1
        # archive.org limits anonymous requests to 3 captures / minute
        # if we're not at the end, rate limit
        if count != totalcount:
            print(f'Waiting {rate} seconds before sending next archive request.')
            sleep(rate)
        break

# write to file to try again later
# this does not discriminate by age, this file will have to be emptied of-
# -unarchivable links from time to time until I code something to do it automatically
writejson(pendingfile, erroredlinks)

# overwrite old links last in case of any uncaught exceptions
# note that this includes all links, including errored ones
# this also happens to remove any stale links not present in the RSS feed
writejson(oldfile, incominglinks)
