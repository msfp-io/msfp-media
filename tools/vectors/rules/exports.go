package rules

// The names msfp-media's generator and a carrier's generator (msfp-spec's,
// for MSFP) use. The code keeps its own names; these are its exported ones.

var GroupName = groupName
var LooksLikeGroup = looksLikeGroup
var Paragraphs = paragraphs
var Tail = tail
var SentenceEnd = sentenceEnd

type Case = playbackCase
type AnswerCase = playbackAnswerCase

const Now = pbNow
const PID = pbPID
const Root = pbRoot
const FilmKey = pbFilmKey
const TestKey = pbTestKey
const ThemeKey = pbThemeKey
const TrackKeyA = pbTrackKeyA
const TrackKeyB = pbTrackKeyB
const TrackKeyC = pbTrackKeyC
const GoneKey = pbGoneKey
const UnreachKey = pbUnreachKey
const OldPID = pbOldPID
const OldDL = pbOldDL

var ContextOf = playbackContextOf

type In = pbIn

var Judge = pbJudge
var Run = pbRun
var Obj = pbObj
var LimitsWith = pbLim
var UseWith = pbUse

type NameCase = mediaNameCase

var MediaType = mediaType
var Encode = encode
var OpenToken = openToken
var OpenTokenValue = openTokenValue
var OpenTokenReason = openTokenReason
var OpenMediaType = openMediaType
var OpenMediaTypeReason = openMediaTypeReason

type Verdict = verdict

var Reason = reason
var CheckInteger = checkInteger
var CheckMediaName = checkMediaName
var CleanName = cleanName

type Object = obj

var Str = str
var Num = num
var SameReason = sameReason
var CheckIJSON = checkIJSON

type MediaRangeOf = mediaRangeOf

var ParseRange = parseRange
var CheckRange = checkRange

type MediaTicket = mediaTicket

var MediaServes = mediaServes
var Purposes = playbackPurposes
var EtagForm = playbackEtagForm
var ObjIDForm = playbackObjIDForm
var TitleKind = playbackTitleKind
var Status = playbackStatus
var Compact = playbackEncode

type Targets = playbackTargets
type Copy = playbackCopy
type Limits = playbackLimits
type Use = playbackUse
type Context = playbackContext
type Started = playbackStarted
type Live = playbackLive

var PickCopy = playbackPickCopy
var PickAudio = playbackPickAudio
var VideoWithin = playbackVideoWithin
var AudioWithin = playbackAudioWithin
var OverCap = playbackOverCap
var QueueEntry = playbackQueueEntry

type Subtitle = playbackSubtitle
type Answer = playbackAnswer
type Asked = playbackAsked

var KeepAnswer = playbackKeepAnswer
var ReadRefusal = playbackReadRefusal

type Reading = playbackReading

var Restart = playbackRestart

type State = playbackState

var BuiltName = playbackBuiltName
var PurposeOf = playbackPurposeOf

// What a carrier's generator uses besides.
var (
	Decode = playbackDecode
	Int    = playbackInt
)

const MaxStreams = playbackMaxStreams

var CheckDecimal = checkDecimal

const MaxInt = maxInt

type LimitRefusal = playbackLimitRefusal

var (
	CheckBody    = checkBody
	CheckDoubles = checkDoubles
)
