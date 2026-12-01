from abc import ABCMeta
import utils
import re

#duration_regex = re.compile("((\d+)\swks)?\s?((\d+)\sd)?\s?((\d+)\shr)?\s?((\d+)\smin)?\s?((\d+)\ssec)?")
duration_pattern = re.compile(
    r"""
    ^\s*
    (?:
        # 1:23:45 or 48:05 or 2:16
        (?:
            (?:(\d+):)?      # hours (optional)
            (\d+)            # minutes
            :
            (\d+)            # seconds
        )
        |
        # 1 hour, 17 minutes / 25 min / 3 min 26 sec
        (?:
            (?:(\d+)\s*w(?:(?:ee)?k)?s?)?\s*,?\s*
            (?:(\d+)\s*d(?:ay)?s?)?\s*,?\s*
            (?:(\d+)\s*h(?:our)?s?)?\s*,?\s*
            (?:(\d+)\s*m(?:in(?:ute)?)?s?)?\s*,?\s*
            (?:(\d+)\s*s(?:ec(?:ond)?)?s?)?
        )
    )
    \s*$
    """,
    re.IGNORECASE | re.VERBOSE
)


class YTMusicItemWrapper(metaclass=ABCMeta): 
    '''
    Base Class for YTMusic item wrappers
    '''

    @classmethod
    def wrap(cls, items: list) -> list:
        '''
        Generator method yielding each list item wrapped 
        '''       
        for item in items:
            yield cls(item)
    
    def __init__(self, item):
        '''
        Initialize class with list item to wrap 
        '''       
        self._item = item
        
    @property
    def is_library_item(self):
        return False

    @property
    def thumbnail(self):
        if 'thumbnails' in self._item and self._item['thumbnails']:
            # Use centralized thumbnail enhancement from utils with video_id fallback
            from utils import get_best_thumbnail
            # Only pass video_id if this object has one (Songs have video_id, Artists don't)
            video_id = getattr(self, 'video_id', None) if hasattr(self, 'video_id') else None
            return get_best_thumbnail(self._item['thumbnails'], video_id)
        return ""

    @property
    def artist_name(self):
        if 'artists' in self._item:
            if isinstance(self._item['artists'], list) and len(self._item['artists']) > 0:
                name = self._item['artists'][0]['name']
                return name if name not in ['Song', 'Album', 'Single'] else self._item['artists'][1]['name']
            else:
                return ''
        else:
            return self._item['artist'] if 'artist' in self._item else ''

    @property
    def artist_id(self):
        if 'artists' in self._item:
            if isinstance(self._item['artists'], list) and len(self._item['artists']) > 0:
                name = self._item['artists'][0]['name']
                artist_item = self._item['artists'][0] if name not in ['Song', 'Album', 'Single'] else self._item['artists'][1]
                return artist_item['id'] if 'id' in artist_item else None


    @property
    def duration(self):
        if 'duration_seconds' in self._item:
            return int(self._item['duration_seconds'])
        elif 'lengthSeconds' in self._item:
            return int(self._item['lengthSeconds'])
        elif 'duration' in self._item and isinstance(self._item['duration'], str):
            m = duration_pattern.match(self._item['duration'])
            if not m:
                return None

            if m.group(2) is not None:  # colon format
                hours = int(m.group(1) or 0)
                minutes = int(m.group(2))
                seconds = int(m.group(3))
            else:  # word format
                weeks = int(m.group(4) or 0)
                days = int(m.group(5) or 0)
                hours = int(m.group(6) or 0)
                minutes = int(m.group(7) or 0)
                seconds = int(m.group(8) or 0)

            duration = (((weeks * 7 + days) * 24 + hours) * 60 + minutes) * 60 + seconds
            utils.log(f"WRAPPER: Parsed duration string '{self._item['duration']}' to {duration}")
            return duration
        else:
            return 0


class GetArtistItemWrapper(YTMusicItemWrapper):
    '''
    Base class for items requiring artist name to be supplied to constructor
    '''

    class InstanceArtistName:
        '''
        Use descriptor as workaround for Librelec 10.6 bug with attributes in multiple inheritance
        '''
        def __get__(self, instance, owner):
            return instance._artist_name

    @classmethod
    def wrap(cls, items, artist_name):
        '''
        Generator method yielding each list item wrapped with artist name from call argument
        '''

        for item in items:
            yield cls(item, artist_name)

    def __init__(self, item, artist_name):
        '''
        Initialize class with list item to wrap 
        '''       
        self._item = item
        self._artist_name = artist_name

    artist_name = InstanceArtistName()


class Song(YTMusicItemWrapper):
    '''
    Wrapper Class for a YTMusic song
    '''

    @property
    def is_playlist_song(self):
        return False

    @property
    def is_video(self):
        return False

    @property
    def video_id(self):
        return self._item['videoId']

    @property
    def title(self):
        return self._item['title']

    @property
    def display_name(self):
        return self.artist_name + " - " + self.title

    @property
    def album_title(self):
        return self._item['album']['name'] if 'album' in self._item and isinstance(self._item['album'], list) else ''

    @property
    def album_id(self):
        return self._item['album']['id'] if 'album' in self._item and isinstance(self._item['album'], list) else None

    @property
    def feedback_token(self) -> str:
        return self._item['feedbackToken'] if 'feedbackToken' in self._item else None

    @property
    def add_token(self) -> str:
        return self._item['feedbackTokens']['add'] if 'feedbackTokens' in self._item and isinstance(self._item['feedbackTokens'], list) else None

    @property
    def remove_token(self) -> str:
        return self._item['feedbackTokens']['remove'] if 'feedbackTokens' in self._item and isinstance(self._item['feedbackTokens'], list) else None

    @property
    def is_library_item(self)->bool:
        return self._item['inLibrary'] if 'inLibrary' in self._item else False


class SongFromVideoId(Song):
    '''
    Wrapper Class for a song obtained from YTMusic.get_song() function
    '''
        
    @property
    def artist_name(self):
        return self._item['author']
        
    @property
    def thumbnail(self):
        if 'thumbnail' in self._item and 'thumbnails' in self._item['thumbnail']:
            from utils import get_best_thumbnail
            # Only pass video_id if this object has one
            video_id = getattr(self, 'video_id', None) if hasattr(self, 'video_id') else None
            return get_best_thumbnail(self._item['thumbnail']['thumbnails'], video_id)
        else:
            return super().thumbnail

class GetAlbumSong(Song):
    '''
    Wrapper Class for a song obtained from YTMusic.get_album() function
    '''
    
    @classmethod
    def wrap(cls, get_album_result):
        '''
        Generator method yielding each list item wrapped with thumbnail from album
        '''
        from utils import get_best_thumbnail
        thumbnail = get_best_thumbnail(get_album_result.get('thumbnails', []))
        #album_title = get_album_result['title']  
        
        for item in get_album_result['tracks']:
            yield cls(item, thumbnail) #, album_title)
    
    def __init__(self, item, thumbnail): #, album_title):
        '''
        Initialize class with list item to wrap 
        '''       
        self._item = item
        #self._album_title = album_title
        self._thumbnail = thumbnail
        
    @property
    def album_title(self):
        #return self._album_title
        return self._item['album']      

    @property
    def thumbnail(self):
        return self._thumbnail      


class PlaylistSong(Song):
    '''
    Wrapper Class for a song which is part of a playlist
    '''
    
    @classmethod
    def wrap(cls, items, playlist_id):
        '''
        Generator method yielding each list item wrapped with artist name from call argument
        '''

        for item in items:
            yield cls(item, playlist_id)
    
    def __init__(self, item, playlist_id):
        '''
        Initialize class with list item to wrap 
        '''       
        self._item = item
        self._playlist_id = playlist_id
        
    @property
    def is_playlist_song(self):
        return True

    @property
    def playlist_id(self):
        return self._playlist_id   


class GetPlaylistSong(PlaylistSong):
    '''
    Wrapper Class for a song obtained from YTMusic.get_playlist() function
    '''
    
    @classmethod
    def wrap(cls, get_playlist_result):
        '''
        Generator method yielding each list item wrapped with artist name from call argument
        '''

        playlist_id = get_playlist_result['id']
        if 'tracks' in get_playlist_result:
            for item in get_playlist_result['tracks']:
                yield cls(item, playlist_id)

class LibrarySong(Song):
    '''
    Wrapper Class for a song read from stored YTMusic library
    '''

    @property
    def is_library_item(self):
        return True

    @property
    def duration(self):
        return self._item['duration']
    
    @property
    def album_title(self):
        return self._item['album']

    @property
    def album_id(self):
        return self._item['album_id']

    @property
    def artist_name(self):
        return self._item['artist']
    
    @property
    def thumbnail(self):
        return self._item['albumart']

    @property
    def remove_token(self):
        return self._item['removeToken']


class LibraryPlaylistSong(PlaylistSong, LibrarySong):
    '''
    Wrapper Class for songs which is part of a playlist read from stored YTMusic library
    '''

    pass


class SongFromParams(Song):
    '''
    Wrapper Class for a song read from play_song params
    '''
    
    @property
    def is_video(self):
        if 'isVideo' in self._item:
            return str.strip(self._item['isVideo']) == 'True'

    @property
    def duration(self):
        if 'duration' in self._item and self._item['duration'] != 'None':
            return int(self._item['duration'])
    
    @property
    def album_title(self):
        if 'album' in self._item:
            return self._item['album']

    @property
    def album_id(self):
        return None

    @property
    def artist_name(self):
        return self._item['artist']
    
    @property
    def thumbnail(self):
        return self._item['albumart']


class Video(Song):
    '''
    Wrapper Class for a video
    '''

    @property
    def is_video(self):
        return True
    

class Playlist(YTMusicItemWrapper):
    '''
    Wrapper Class for a playlist
    '''

    @property
    def playlist_id(self):
        if not 'playlistId' in self._item:
            return self._item['browseId'][2:]
        return self._item['playlistId']

    @property
    def playlist_name(self):
        return self._item['title']
    
    @property
    def count(self):
        if 'count' in self._item:
            return self._item['count']

    @property
    def description(self):
        if 'description' in self._item:
            return self._item['description']

    @property
    def artist_name(self) -> str:
        if 'author' in self._item:
            if isinstance(self._item['author'], dict):
                return self._item['author']['name']
            elif isinstance(self._item['author'], str):
                return self._item['author']
        else:
            return super().artist_name

    @property
    def artist_id(self) -> str:
        if 'author' in self._item and isinstance(self._item['author'], dict):
            return self._item['author']['id']
        else:
            return super().artist_id

    @property
    def is_owned(self) -> bool:
        if 'owned' in self._item:
            return self._item['owned']
        else:
            return False


class LibraryPlaylist(Playlist): 
    '''
    Wrapper Class for a playlist read from stored YTMusic library
    '''

    @property
    def is_library_item(self):
        return True

    @property
    def playlist_id(self):
        return self._item['playlist_id']

    @property
    def playlist_name(self):
        return self._item['name']
    
    @property
    def thumbnail(self):
        return self._item['arturl']
    
    @property
    def is_owned(self):
        return self._item['owned']

class Album(YTMusicItemWrapper):
    '''
    Wrapper Class for an album
    '''
    
    @property
    def album_title(self):
        return self._item['title'] if 'title' in self._item else ''

    @property
    def album_id(self):
        if 'browseId' in self._item:
            return self._item['browseId']

    @property
    def description(self):
        return self._item['description'] if 'description' in self._item else ''
            

class LibraryAlbum(Album):
    '''
    Wrapper Class for an album read from stored YTMusic library
    '''
    
    @property
    def is_library_item(self):
        return True

    @property
    def thumbnail(self):
        return self._item['albumart']

    @property
    def album_title(self):
        return self._item['album']

    @property
    def album_id(self):
        return self._item['album_id']

    @property
    def artist_name(self):
        return self._item['artist']


class HomeAlbum(Album):
    '''
    Wrapper Class for an album obtained from YTMusic.get_home() function
    '''
    
    @property
    def artist_name(self):
        return self._item['year'] if 'year' in self._item else super().artist_name


class GetArtistAlbum(Album, GetArtistItemWrapper):
    '''
    Wrapper Class for an album obtained from YTMusic.get_artist() function
    '''

    pass

    
class Artist(YTMusicItemWrapper):
    '''
    Wrapper Class for an artist
    '''

    @property
    def artist_id(self):
        if 'browseId' in self._item:
            return self._item['browseId']
        else:
            return super().artist_id
         
    @property
    def shuffle_id(self):
        if 'shuffleId' in self._item:
            return self._item['shuffleId']

    @property
    def radio_id(self):
        if 'radioId' in self._item:
            return self._item['radioId']


class LibraryArtist(Artist):
    '''
    Wrapper Class for an artist read from stored YTMusic library
    '''

    @property
    def is_library_item(self):
        return True

    @property
    def artist_name(self):
        return self._item['artist']

    @property
    def thumbnail(self):
        return self._item['artistArtRef']


class HomeArtist(Artist):
    '''
    Wrapper Class for an artist obtained from YTMusic.get_artist() function
    '''

    @property
    def artist_name(self):
        if 'title' in self._item:
            return self._item['title']
        else:
            return super().artist_name

class Channel(Artist):
    '''
    Wrapper Class for a channel
    '''

    @property
    def type(self) -> str:
        if 'type' in self._item:
            return self._item['type']

class Podcast(YTMusicItemWrapper):
    '''
    Wrapper Class for a podcast
    '''

    @property
    def podcast_id(self):
        if not 'playlistId' in self._item:
            return self._item['browseId'][4:]
        return self._item['playlistId']

    @property
    def podcast_name(self):
        return self._item['title']

    @property
    def count(self):
        if 'count' in self._item:
            return self._item['count']

    @property
    def description(self):
        if 'description' in self._item:
            return self._item['description']

    @property
    def artist_name(self):
        if 'author' in self._item:
            return self._item['author']['name']
        else:
            return super().artist_name

    @property
    def artist_id(self):
        if 'author' in self._item:
            return self._item['author']['id']
        else:
            return super().artist_id


class Episode(Video):
    '''
    Wrapper Class for episodes, a special class of videos
    '''

    pass

class GetPodcastEpisode(Episode):
    '''
    Wrapper Class for an episode obtained from YTMusic.get_podcast() function
    '''

    @classmethod
    def wrap(cls, get_podcast_result):
        '''
        Generator method yielding each list item wrapped with artist name from call argument
        '''

        author_name = get_podcast_result['author']['name']
        author_id = get_podcast_result['author']['id']

        if 'episodes' in get_podcast_result:
            for episode in get_podcast_result['episodes']:
                yield cls(episode, author_name, author_id)


    def __init__(self, item, author_name, author_id):
        '''
        Initialize class with list item to wrap 
        '''       
        self._item = item
        self._author_name = author_name
        self._author_id = author_id
        
    @property
    def artist_name(self):
        return self._author_name

    @property
    def artist_id(self):
        return self._author_id


class GetArtistEpisode(Video, GetArtistItemWrapper):
    '''
    Wrapper Class for an episode obtained from YTMusic.get_artist() function
    '''

    pass