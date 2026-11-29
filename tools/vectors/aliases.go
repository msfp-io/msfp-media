package main

import "msfp-media/tools/vectors/rules"

// The rules of the language and their cases, from the rules package, by
// the names this program's code uses.

var groupName = rules.GroupName
var looksLikeGroup = rules.LooksLikeGroup
var paragraphs = rules.Paragraphs
var tail = rules.Tail
var sentenceEnd = rules.SentenceEnd

type playbackCase = rules.Case
type playbackAnswerCase = rules.AnswerCase

const pbNow = rules.Now
const pbPID = rules.PID
const pbRoot = rules.Root
const pbFilmKey = rules.FilmKey
const pbTestKey = rules.TestKey
const pbThemeKey = rules.ThemeKey
const pbTrackKeyA = rules.TrackKeyA
const pbTrackKeyB = rules.TrackKeyB
const pbTrackKeyC = rules.TrackKeyC
const pbGoneKey = rules.GoneKey
const pbUnreachKey = rules.UnreachKey
const pbOldPID = rules.OldPID
const pbOldDL = rules.OldDL

var playbackContextOf = rules.ContextOf

type pbIn = rules.In

var pbJudge = rules.Judge
var pbRun = rules.Run
var pbObj = rules.Obj
var pbLim = rules.LimitsWith
var pbUse = rules.UseWith

type mediaNameCase = rules.NameCase

var mediaType = rules.MediaType
var encode = rules.Encode
var openToken = rules.OpenToken
var openTokenValue = rules.OpenTokenValue
var openTokenReason = rules.OpenTokenReason
var openMediaType = rules.OpenMediaType
var openMediaTypeReason = rules.OpenMediaTypeReason

type verdict = rules.Verdict

var reason = rules.Reason
var checkInteger = rules.CheckInteger
var checkDecimal = rules.CheckDecimal
var checkMediaName = rules.CheckMediaName
var cleanName = rules.CleanName

type obj = rules.Object

var str = rules.Str
var num = rules.Num
var sameReason = rules.SameReason
var checkIJSON = rules.CheckIJSON

type mediaRangeOf = rules.MediaRangeOf

var parseRange = rules.ParseRange
var checkRange = rules.CheckRange

type mediaTicket = rules.MediaTicket

var mediaServes = rules.MediaServes
var playbackPurposes = rules.Purposes
var playbackEtagForm = rules.EtagForm
var playbackObjIDForm = rules.ObjIDForm
var playbackTitleKind = rules.TitleKind
var playbackStatus = rules.Status
var playbackEncode = rules.Compact

type playbackCopy = rules.Copy
type playbackLimits = rules.Limits
type playbackUse = rules.Use
type playbackContext = rules.Context
type playbackStarted = rules.Started
type playbackLive = rules.Live

var playbackPickCopy = rules.PickCopy
var playbackPickAudio = rules.PickAudio
var playbackVideoWithin = rules.VideoWithin
var playbackAudioWithin = rules.AudioWithin
var playbackOverCap = rules.OverCap
var playbackQueueEntry = rules.QueueEntry

type playbackSubtitle = rules.Subtitle
type playbackAnswer = rules.Answer
type playbackAsked = rules.Asked

var playbackKeepAnswer = rules.KeepAnswer
var playbackReadRefusal = rules.ReadRefusal

type playbackReading = rules.Reading

var playbackRestart = rules.Restart

type playbackState = rules.State

var playbackBuiltName = rules.BuiltName
var playbackPurposeOf = rules.PurposeOf

var (
	checkBody    = rules.CheckBody
	checkDoubles = rules.CheckDoubles
)

// Video section 5.4's table and 5.3's cap, one rule for playing's answer
// and video's.
var servedFormOK = rules.ServedFormOK

const videoMaxSubtitles = rules.VideoMaxSubtitles
