import math

#This script takes the swell height, period, tide height and uses those variables to estimate how the surf will look in Lyall Bay, such as how high the wave will be when it breaks, how it will break and how far apart sets are

#All equations that are used are from The University of Manchester, Hydraulics 3, Lecture Notes (Dr David Apsley), B. Waves, 2. Wave transformation slides

GRAV = 9.81
AVGWAVEPERSET = 5 #avg waves in a set is basically incalculabe (too many variables) so an average is set
SEABEDDEPTH = 2 #seabed depth at mean sea level in meters, depth is based on bathymetry of Lyall Bay and (from personal experiece) where waves tend to break
SEABEDSLOPE = 0.02 #the rise/run of the shoreline to about where the waves break, this is based on bathymetry of Lyall Bay and how far out the waves break

# the default preferences for each experience level
#used by app.py /preferences so that user can override if they want to
EXPERIENCE_DEFAULTS = {
    "beginner": {"minHeight": 0.30, "maxHeight": 0.91, "minPeriod": 6, "maxPeriod": 10},
    "intermediate": {"minHeight": 0.61, "maxHeight": 1.22, "minPeriod": 10, "maxPeriod": 14},
    "advanced": {"minHeight": 1.22, "maxHeight": None, "minPeriod": 14, "maxPeriod": None},
}

class WaveConditions:
    #calculates what a set would look like based on swell and tide data

    def __init__(self, swellHeight, swellPeriod, tideHeight=0.0):
        #validating input
        if swellHeight < 0:
            raise ValueError("Swell height cannot negative value")
        if swellPeriod <= 0:
            raise ValueError("Swell period has to be more than 0")
        if SEABEDDEPTH + tideHeight <= 0:
            raise ValueError("Tide height can't cause actual depth to be zero or less")

        self.swellHeight = swellHeight
        self.swellPeriod = swellPeriod
        self.tideHeight = tideHeight

    def effectiveDepth(self):
        #calculates current water depth based on tide

        return SEABEDDEPTH + self.tideHeight

    def waveSpeed(self):
        #calculates a rough estimate of how fast the wave will move based on gravity and the effective depth

        #moves at speed relative to the size of the silhouette scale

        return math.sqrt(GRAV * self.effectiveDepth())

    def deepwaterWavelength(self):
        #Finds out how long the wave is while it's out in deep water before it's effected by the seabed

        #this value (L0) is used to calcualate the breaker index and Irribarren number

        return (GRAV * self.swellPeriod**2)/(2*math.pi)

    def breakerIndex(self):
        #find out how big a wave needs to be, based on the depth, before it can break, which uses the seabed slope

        #the formula used here needs the breaking height to get the breaker height index, while the breaker height index also needs the breaking height to estimate the BHI, both of which we dont have, so the offshore swell height is used instead

        m = SEABEDSLOPE
        L0 = self.deepwaterWavelength()

        if L0 <= 0:
            return 0.78 #if the value is negative, this number is the fallback as a standard slop average

        a = 43.8*(1-math.exp(-19*m))
        b = 1.56/(1+math.exp(-19.5*m))

        gamma_b = b - a * (self.swellHeight/(2*math.pi*L0))

        #boundary safety - gamma_b realistically shouldn't be a negative value nor too large, so its been limited to a realisitic physical range

        return max(0.4, min (gamma_b, 1.2))

    def breakingHeight(self):
        #estimates how big the wave will actually be once it breaks in Lyall Bay

        #uses the depth limit estimate and the offshore swell height so that the resulting height doesn't unrealistically exceed what the swell is capable of producing

        depthLimitedHeight = self.breakerIndex() * self.effectiveDepth()
        return min (self.swellHeight*1.3, depthLimitedHeight + self.swellHeight*.4)

    def irribarrenNum(self):
        #calcualtes and predicts what type of wave it'll be (spilling, plunging or surging)

        L0 = self.deepwaterWavelength()

        #boundary safety, incase either the wavelength/height is zero or a negative value
        if L0 <= 0 or self.swellHeight <= 0:
            return 0.0

        steepness = self.swellHeight / L0
        return SEABEDSLOPE / math.sqrt(steepness)

    def breakerType(self):
        #determines whether the wave will be spilling, plunging or surging based on the irribarren value

        irribarren = self.irribarrenNum()

        #checks to see what type it is
        if irribarren < 0.5:
            return "spilling"
        elif irribarren < 3.3:
            return "plunging"
        else:
            return "surging"

    def setInterval(self):
        #gives the user an estimate on how much time there will be between sets, which can be used to know how much time they have paddling out before the next set hits

        return self.swellPeriod*AVGWAVEPERSET

    def heightRatio(self):
        #calculate the ratio between the height of a person to the size of the wave face

        personHeight = 1.7
        return self.breakingHeight()/personHeight

