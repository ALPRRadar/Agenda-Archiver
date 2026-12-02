oldfile = '~/Code/old links.json'
pendingfile = '~/Code/pending links.json'
rsslink = 'https://alprradar.com/calendar/feed/'
useragent = "moosetwin's ALPR agenda archiver at https://codeberg.org/moosetwin/ALPR-Radar-Agenda-archiver"

import feedparser # rss
import os # not technically required
import json # saving/retrieving list of links to/from disk
from time import sleep
import savepagenow # page archival
from traceback import print_exception

from savepagenow.exceptions import UnknownError # debugging

oldfile = os.path.expanduser(oldfile)
pendingfile = os.path.expanduser(pendingfile)
rss = feedparser.parse(rsslink)

def readjson(filepath):
    try:
        with open(filepath, mode='r') as file:
            return json.load(file)
    except FileNotFoundError:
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
if newlinks:
    print(f'Number of agendas to be archived: {len(newlinks)}')
else:
    print('No agendas need to be archived.')

# archive links, writing down any failed ones for next time
erroredlinks = []
count = 1 # cosmetic count
for link in newlinks:
    # could cache the newlinks length here but I don't need to
    print(f'Archiving {link} ({count}/{len(newlinks)})')
    try:
        savepagenow.capture_or_cache(link, user_agent=useragent)
        # archive.org limits anonymous requests to 3 captures / minute.
        # For now, I don't know how savepagenow handles HTTP 429, (or any of the other codes)
        # so I'm only doing 1 capture per minute (I don't need fast speeds)
        sleep(60)
    # lazy catch-all for now
    except Exception as exc: # seen exceptions: UnknownError
        erroredlinks.append(link)
        # TODO: in the future, notify user a different way when running headless
        print(f'Archival failed! Exception raised was:')
        print_exception(exc)
    count += 1

# write to file to try again later
writejson(pendingfile, erroredlinks)

# overwrite old links last in case of any uncaught exceptions
writejson(oldfile, incominglinks)