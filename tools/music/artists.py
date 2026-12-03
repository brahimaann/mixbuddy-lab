# Primary artist -> "genre/style". Built from what I know about each artist;
# playlist fallbacks below cover the ones I don't know.
A = """
03 Greedo=rap/west|031CHOPPA=afro/amapiano|070 Shake=rnb/alt-rnb|1 9 0 5=club/ghetto-tech|1T1=caribbean/bouyon
2 Chainz=rap/trap|21 Savage=rap/trap|22nd Jim=rap/street|2bto=afro/coupe-decale|2Rare=club/jersey
3Dcam=rap/street|42 Dugg=rap/street|438 Tok=rap/street|50 Cent=rap/street|51 June=rap/street|69 Boyz=club/miami-bass
702=rnb/90s|9DAYS=rap/street|[ K S R ]=rnb/alt-rnb|A Boogie Wit da Hoodie=rap/melodic|A$AP ANT=rap/lyrical
A$AP Ferg=rap/trap|A$AP Rocky=rap/trap|A1 Hunna=rap/uk|Aaliyah=rnb/90s|Aaron May=rap/melodic|Adekunle Gold=afro/afrobeats
Afara Tsena=afro/afrobeats|AJ Tracey=rap/uk|AkiidMusiq=rap/street|Akon=rnb/00s|Alina Baraz=rnb/alt-rnb|Alkaline=caribbean/dancehall
Aluna=club/house|Ama=rnb/alt-rnb|Amaarae=afro/alte|ANATII=afro/amapiano|Anonymuz=rap/street|AntsLive=rap/uk
Anwar Noire=rap/street|Arctic Monkeys=alt/rock|Ari Lennox=rnb/neo-soul|Asake=afro/afrobeats|Ashanti=rnb/00s
Asi Kemera=afro/afrobeats|ATM Danny=rap/street|August Alsina=rnb/10s|AverySunshine=rnb/neo-soul|Ayra Starr=afro/afrobeats
Azizi Gibson=rap/lyrical|Baby D=rap/southern|Baby Keem=rap/trap|Baby Smoove=rap/street|BabyChiefDoit=club/ghetto-tech
Babyfxce E=rap/street|Bad Bunny=latin/reggaeton|Bahamadia=rap/lyrical|Bally Baby=rap/street|Banes World=alt/indie
Bankroll Fresh=rap/trap|BashfortheWorld=rap/west|Bawo=rap/uk|Bel Cobain=rap/lyrical|Bell Biv DeVoe=rnb/90s|Beyoncé=rnb/00s
Big Homiie G=rap/street|Big Moochie Grape=rap/street|Big Sean=rap/trap|Big Tuck=rap/southern|BIG30=rap/street
Biig Piig=rnb/alt-rnb|BINA=rnb/alt-rnb|BJ The Chicago Kid=rnb/neo-soul|Black Eyed Peas=rap/pop|bLAck pARty=rnb/alt-rnb
Blackstreet=rnb/90s|Blanco=rap/uk|BLK ODYSSY=rnb/neo-soul|Bloody Civilian=afro/alte|BlueBucksClan=rap/west
Bob Marley & The Wailers=caribbean/reggae|Bobby V=rnb/00s|Boom Shaka=caribbean/reggae|Boosie Badazz=rap/southern
Brent Faiyaz=rnb/trapsoul|Bruno Mars=rnb/pop|Bryson Tiller=rnb/trapsoul|Brzo Trči Ljanmi=rap/trap|Bucky Raw=rap/street
Buju Banton=caribbean/reggae|Burna Boy=afro/afrobeats|Busta Rhymes=rap/lyrical|BXKS=caribbean/dancehall|BZ=rap/street
Byron Messia=caribbean/dancehall|Cadenza=afro/afro-house|Caleborate=rap/west|Carmy Love=rnb/trapsoul|Cartel Bo=rap/street
Cash Kidd=rap/street|Ceeka RSA=afro/amapiano|Central Cee=rap/uk|Charles Bradley=soul/classic|Che=rap/trap|Cherrelle=soul/boogie
Chief Keef=rap/street|Childish Gambino=rnb/alt-rnb|Chop Daily=afro/afrobeats|Chozen 1ne=rap/melodic|Chris Brown=rnb/10s
Chuddy K=afro/afrobeats|Ciara=rnb/00s|CIZA=afro/amapiano|CKay=afro/afrobeats|Cleo Sol=rnb/neo-soul|Coach Joey=rap/street
Col3trane=rnb/alt-rnb|Collie Buddz=caribbean/reggae|Coolio=rap/west|Cor Blanco=rap/street|Crime Mob=rap/southern
D Juno=afro/afrobeats|D4L=rap/southern|DaBaby=rap/street|DaBoii=rap/west|Damian Marley=caribbean/reggae|Damjonboi=rap/street
Daniel Caesar=rnb/alt-rnb|Dave=rap/uk|Dave East=rap/street|Dave Nunes=latin/funk-br|Davido=afro/afrobeats|DB.Boutabag=rap/street
Dean Blunt=alt/indie|Dee Mula=rap/street|DENNIS=latin/funk-br|Desouza=afro/afrobeats|DESTIN CONRAD=rnb/alt-rnb
Destiny's Child=rnb/90s|dialE=rnb/alt-rnb|Diamond Platnumz=afro/afrobeats|Digga=rap/street|dj blackpower=club/ghetto-tech
DJ Khaled=rap/trap|DJ Maphorisa=afro/amapiano|Dj Smallz=afro/amapiano|DJ Spinn=club/footwork|DJ Tunez=afro/afrobeats
DJ Tutuss=afro/afro-house|Dj Uncle Al=club/miami-bass|Doe Boy=rap/trap|Doechii=rap/lyrical|Don Omar=latin/reggaeton
Don Toliver=rap/melodic|Donell Jones=rnb/90s|Dotorado Pro=afro/afro-house|Drake=rap/melodic|Drakeo the Ruler=rap/west
DRB Lasgidi=afro/alte|Drewbyrd=rap/west|Duke Deuce=rap/street|Earth=soul/classic|ELIZA=rnb/alt-rnb|Elujay=rnb/alt-rnb
ENNY=rap/uk|Eric IV=rnb/alt-rnb|Erykah Badu=rnb/neo-soul|Espoir 2000=afro/coupe-decale|EST Gee=rap/street|Ethel=rnb/alt-rnb
F.L.Y. (Fast Life Yungstaz)=rap/southern|Fallon=rnb/alt-rnb|Famous John=rap/street|Famous Pluto=afro/afrobeats|Fantasia=rnb/00s
Fasina=afro/afrobeats|Faye Meana=rnb/neo-soul|Faygee=afro/afrobeats|Felo Le Tee=afro/amapiano|Fergie=rap/pop|Fetty P Franklin=rap/street
ffawty=rap/street|Field Mob=rap/southern|Fiji=caribbean/reggae|Fireboy DML=afro/afrobeats|FMB DZ=rap/street|Fob Huncho=rap/street
Free Nationals=rnb/neo-soul|Free Party=rnb/alt-rnb|Future=rap/trap|Fyahbwoy=latin/reggae|G Herbo=rap/street|Gabzy=afro/afroswing
Ghost Town DJs=club/miami-bass|Gino J=rap/street|Ginuwine=rnb/90s|GIVĒON=rnb/alt-rnb|Go Yayo=rap/street|Goapele=rnb/neo-soul
Goldmax=afro/amapiano|Grace Sorensen=rnb/alt-rnb|greek=rap/melodic|Greentea Peng=rnb/neo-soul|Gregory Isaacs=caribbean/reggae
Groove Theory=rnb/90s|GROOVY=club/jersey|Gwamz=afro/afrobeats|Hayez=rap/street|Hd4president=rap/street|Hood Tali=rap/street
Hotel Ugly=alt/indie|House of Pharaohs=rap/uk|House of Shem=caribbean/reggae|Hurricane Chris=rap/southern|Héctor El Father=latin/reggaeton
Icewear Vezzo=rap/street|Icez=rap/street|Illa J=rnb/neo-soul|Ino Casablanca=rap/trap|Isaiah Rashad=rap/lyrical|J Hus=afro/afroswing
J. Cole=rap/lyrical|Jab King=rap/street|Jack Harlow=rap/pop|Jafrass=caribbean/dancehall|Jamie Foxx=rnb/00s|Jamilah Barry=rnb/alt-rnb
Janet Jackson=rnb/90s|Jasse=rap/street|Jay Silva=rap/street|JayDaYoungan=rap/street|JayO Sama=rap/street|JaySoCold=rap/street
Jayson Cash=rap/street|JAŸ-Z=rap/lyrical|Jedz=rap/street|Jelani Blackman=rap/uk|Jeremih=rnb/10s|Jerome Thomas=rnb/neo-soul
jhonniedamnd=rap/street|JID=rap/lyrical|Jill Scott=rnb/neo-soul|Jim Legxacy=rap/uk|Jizzle=rap/street|Joey Bada$$=rap/lyrical
John Mackk=rap/west|Jordy=rnb/alt-rnb|Jorja Smith=rnb/neo-soul|Joseph McFashion=rap/street|Josey=afro/afrobeats|Josh Heinrichs=caribbean/reggae
Juice WRLD=rap/melodic|Julian Marley=caribbean/reggae|Justin Timberlake=rnb/00s|JUVENILE=rap/southern|Kanye West=rap/lyrical
KAYTRAMINÉ=club/house|KAYTRANADA=club/house|Kelly Clarkson=alt/pop|Kelz2busy=rap/street|Kem=rnb/neo-soul|Kendrick Lamar=rap/lyrical
Kenny Mason=rap/lyrical|Kevin Gates=rap/melodic|Key Glock=rap/street|Khallion=caribbean/dancehall|kiLL edward=rnb/alt-rnb
KiLLOWEN=rap/uk|King Promise=afro/afrobeats|King Von=rap/street|Kirk Franklin=soul/gospel|Klassik Frescobar=caribbean/kompa
Kodak Black=rap/street|Kofi Stone=rap/uk|Kool & The Gang=soul/funk|KP SKYWALKA=rap/street|Kpanto=afro/afrobeats|Kranium=caribbean/dancehall
KUR=rap/street|Ky-Mani Marley=caribbean/reggae|L.T.D=soul/classic|La Fève=rap/trap|Larry June=rap/west
Larry Lovestein & The Velvet Revival=soul/classic|LaRussell=rap/west|Latto=rap/trap|Lazuli=afro/afrobeats|Leiah=rnb/alt-rnb|Lelo=rap/street
Leona Lewis=rnb/pop|Les Nubians=rnb/neo-soul|Level=rap/street|Libianca=afro/afrobeats|Lil Baby=rap/trap|Lil Durk=rap/street
Lil Gray=rap/street|Lil Jon=rap/southern|Lil Jon & The East Side Boyz=rap/southern|Lil Mama=rap/southern|Lil Nuka=rap/street
Lil Tecca=rap/melodic|Lil Tjay=rap/melodic|Lil Uzi Vert=rap/trap|Lil Wayne=rap/southern|Lil Yachty=rap/trap|Lil Zay Osama=rap/street
Lil' Troy=rap/southern|Lizzie Berchie=rnb/alt-rnb|Lloyd=rnb/00s|Lo Village=rnb/alt-rnb|Lokowat=afro/kizomba|Loose Ends=soul/boogie
Lord Apex=rap/lyrical|Louis Culture=rap/uk|LoveRance=rap/west|LoverboyBass=rnb/alt-rnb|LUCKI=rap/trap|Lucy Pearl=rnb/90s
Lud Foe=rap/street|Luh Soldier=rap/street|Luh Tyler=rap/street|Luniz=rap/west|Luther Vandross=soul/classic|M00tion=afro/amapiano
Mabel=rnb/pop|Mac Miller=rap/lyrical|Machel Montano=caribbean/soca|MADEINPARRIS=rap/street|Major_Keys=afro/amapiano|Malz Monday=rap/lyrical
Marco McKinnis=rnb/neo-soul|Mark Morrison=rnb/90s|Marvin Gaye=soul/classic|Mbrown=rap/street|Medikal=afro/afrobeats|Meek Mill=rap/street
Meiway=afro/coupe-decale|melvitto=afro/afroswing|Merges=rnb/alt-rnb|Metro Boomin=rap/trap|Michael Jackson=soul/pop|Michael McDonald=soul/classic
Midas the Jagaban=afro/afrobeats|Mike Sherm=rap/west|MiMS=rap/street|Mishka=caribbean/reggae|Missy Elliott=rap/southern|Money Man=rap/trap
MoneyMarr=rap/street|Montell Jordan=rnb/90s|MOSES CGB=rap/street|Mulatoh Prod=afro/afro-house|Mungo's Hi Fi=caribbean/reggae
Mustafa=alt/folk|Mustard=rap/west|MXXWLL=club/house|N.E.R.D=rap/lyrical|Nanku=afro/afrobeats|Nardo Wick=rap/street
Nas & Damian Jr. Gong Marley=rap/lyrical|NAV=rap/melodic|Nay Speaks=rnb/alt-rnb|NBA Youngboy=rap/street|Nicki Minaj=rap/trap
Nicki Nicole=latin/latin-pop|Nippa=afro/afrobeats|Nipsey Hussle=rap/west|Niyorah=caribbean/reggae|Noriko Miyamoto=alt/jazz|Nujabes=alt/jazz-hop
Nuk=rap/street|oakland=rap/west|OB OBrien=rap/melodic|Odeal=afro/afroswing|Offset=rap/trap|OG Maco=rap/trap|Ogranya=afro/afrobeats
OHGEESY=rap/west|Ojerime=rnb/alt-rnb|Olli P=afro/afroswing|OMAH LAY=afro/afrobeats|OMB Peezy=rap/street|Oscar #Worldpeace=rap/uk
OSHUN=rnb/neo-soul|OT7 Quanny=rap/street|Outkast=rap/southern|PARTYOF2=rap/street|Patrice Rushen=soul/boogie|Peezy=rap/street
Phony Ppl=rnb/neo-soul|Planet Giza=rnb/neo-soul|Pooh Shiesty=rap/street|Pratt & Moody=rnb/neo-soul|Premo Rice=rap/lyrical
Pressure Busspipe=caribbean/reggae|Pritt=rap/street|Protoje=caribbean/reggae|Punz=caribbean/dancehall|Qendresa=rnb/alt-rnb
Quad City DJ's=club/miami-bass|Quavo=rap/trap|Quin Nfn=rap/street|R.K.M & Ken-Y=latin/reggaeton|Rae Sremmurd=rap/trap
Ragz Originale=rnb/alt-rnb|Rauw Alejandro=latin/reggaeton|Reflection Eternal=rap/lyrical|Rema=afro/afrobeats|Remble=rap/west
Reo=rap/melodic|Rich Gang=rap/trap|Rick Ross=rap/trap|Ricky Bishop=caribbean/kompa|Rico Ace=rap/street|Ridge=caribbean/bouyon
Rihanna=rnb/pop|Rob Base & DJ EZ Rock=rap/lyrical|Rod Wave=rap/melodic|Roddy Ricch=rap/melodic|Ruger=afro/afrobeats|Rvfv=latin/latin-pop
Ryan Trey=rnb/trapsoul|Sada Baby=rap/street|Sage The Gemini=rap/west|Sainté=rap/uk|Sam Hunt=alt/country|Santana=alt/rock
Sauce Walka=rap/southern|Scrim=rap/trap|Sdotbraddy=rnb/alt-rnb|Sean Paul=caribbean/dancehall|Senkulive=rap/street
Serge Beynaud=afro/coupe-decale|Sethii Shmactt=rap/street|Sheck Wes=rap/trap|Shine P=rap/street|shonci=latin/funk-br
ShooterGang Kony=rap/west|Shordie Shordie=rap/melodic|Show Dem Camp=afro/alte|Sideshow=rap/west|SINN6R=rap/street|SiR=rnb/neo-soul
Skiifall=caribbean/dancehall|SkillinJah=caribbean/reggae|Skip Marley=caribbean/reggae|Skrilla=rap/street|Smino=rap/lyrical
Smooth Touch=club/house|Snoh Aalegra=rnb/alt-rnb|Snoop Dogg=rap/west|SOB X RBE=rap/west|SOFT THANG=club/ghetto-tech|Solo B=rap/street
Soul For Real=rnb/90s|Soulja Boy=rap/southern|SouthsideSmoke=rap/street|SPINALL=afro/afrobeats|Stan and the Earth Force=caribbean/reggae
StarBoy=afro/afrobeats|Stephen Marley=caribbean/reggae|Steve Lacy=rnb/alt-rnb|Stormzy=rap/uk|Strafe=club/house|Sugoi=rap/lyrical
Swiss=caribbean/reggae|Sy Ari Da Kid=rap/melodic|T MULLA=rap/street|T-Pain=rnb/00s|T-Wayne=rap/street|T.I=rap/southern|Taifunds=rap/uk
Tay B=rap/street|Tay Iwar=afro/alte|Tee Grizzley=rap/street|Tems=afro/alte|Teni=afro/afrobeats|The Game=rap/west|The Gap Band=soul/funk
The Notorious B.I.G=rap/lyrical|The Silhouettes Project=rnb/neo-soul|The Szns=rap/melodic|The Whispers=soul/classic|THE-DREAM=rnb/00s
Theeyloveaj=rap/street|theMIND=rnb/alt-rnb|Theodora=club/house|threetwenty=rnb/alt-rnb|Tinashe=rnb/10s|Tinie Tempah=rap/uk
TitoM=afro/amapiano|Tiwa Savage=afro/afrobeats|TLC=rnb/90s|Tota=rap/street|Trae=rap/southern|Trae Tha Truth=rap/southern
Travis Porter=rap/southern|Travis Scott=rap/trap|Trey Songz=rnb/10s|Tribal Seeds=caribbean/reggae|Trill Family=rap/southern
Trippie Redd=rap/melodic|Twista=rap/lyrical|Tyga=rap/west|Tyla=afro/amapiano|Tyler=rap/lyrical|Tyler ICU=afro/amapiano|TYSON=latin/funk-br
uChill=club/house|Ukweli=afro/afrobeats|Uncle Waffles=afro/amapiano|Uppity=rnb/alt-rnb|Urban Beatz Crew=club/jersey|USHER=rnb/00s
V.I.C=rap/southern|vbnd=rnb/alt-rnb|Venna=rnb/neo-soul|VHOOR=latin/funk-br|Vibbar=rap/street|Victony=afro/afrobeats|Vivian Green=rnb/neo-soul
Vybz Kartel=caribbean/dancehall|Waka Flocka Flame=rap/trap|WesLi D=rap/street|WhiteboyCameWitDaBag=rap/street|Wisin & Yandel=latin/reggaeton
Wizkid=afro/afrobeats|Wizz Havinn=rap/street|WSTRN=afro/afroswing|XXXTENTACION=rap/melodic|Ying Yang Twins=rap/southern|Yo Gotti=rap/street
Young Dolph=rap/street|Young M.A=rap/street|Young Money=rap/trap|Young Nudy=rap/trap|Young Stoner Life=rap/trap|Young Thug=rap/trap
YoungBoy Never Broke Again=rap/street|Youngiz=rap/uk|YT=rap/uk|YTK=rap/uk|Yung L.A.=rap/southern|Yung Miami=rap/trap
Yungeen Ace=rap/street|Zaylevelten=afro/afrobeats|Zerb=afro/afro-house|Zerrydl=afro/afrobeats|Zhané=rnb/90s|ZHU=club/house
Migos=rap/trap|BenjiFlow=rnb/alt-rnb|Runtown=afro/afrobeats|Zinoleesky=afro/afrobeats|zo5=rnb/alt-rnb|Zukenee=rap/street|Fg Cheick Oumar=afro/coupe-decale
"""
ART = {}
for line in A.strip().splitlines():
    for kv in line.split("|"):
        k, v = kv.rsplit("=", 1)
        ART[k.strip()] = v.strip()
# playlist fallback for artists I don't know (low confidence)
PL = {"Sanktuary": "club/ghetto-tech", "AO SINGULARITY": "afro/amapiano", "Ole faithfull": "rap/street"}
# title-level fixes where the artist's usual genre is wrong for this track
TITLE = {"Amapiano": "afro/amapiano", "Space Jam": "club/miami-bass", "Alter Ego (KAYTRANADA Remix)[with JT]": "club/house",
         "Bass National Anthem": "club/miami-bass", "Electro-Ghetto feat. DJ Omega": "club/ghetto-tech",
         "Put your Hands up for Detroit (N-ter Rem": "club/ghetto-tech", "Can't Believe (feat. Ty Dolla $ign & Wiz": "caribbean/dancehall"}
