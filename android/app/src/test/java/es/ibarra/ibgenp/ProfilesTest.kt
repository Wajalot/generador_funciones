package es.ibarra.ibgenp

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ProfilesTest {
    @Test
    fun yfS201Factors() {
        assertEquals(7.5, FlowMeter.frequencyHz(1.0, YF_S201_HZ_PER_LPM), 1e-12)
        assertEquals(225.0, FlowMeter.frequencyHz(30.0, YF_S201_HZ_PER_LPM), 1e-12)
        assertEquals(450.0, FlowMeter.pulsesPerLitre(YF_S201_HZ_PER_LPM), 1e-12)
        assertEquals(450L, FlowMeter.pulses(1.0, YF_S201_HZ_PER_LPM))
        assertEquals(113L, FlowMeter.pulses(0.25, YF_S201_HZ_PER_LPM))  // 112,5 rounds up
        assertEquals(6.0, burstSeconds(450, 75.0), 1e-12)
    }

    @Test
    fun builtInProfiles() {
        val litre = BUILT_IN_PROFILES.single { it.pulses != null }
        assertEquals(450L, litre.pulses)
        assertEquals(75.0, litre.frequencyHz, 0.0)
        assertTrue(BUILT_IN_PROFILES.all { it.builtIn && it.problem() == null })
    }

    @Test
    fun descriptions() {
        assertEquals("7,50000 Hz · 50,00 % · continua", Profile("a", 7.5, 50.0).description())
        assertEquals("450 pulsos a 75,0000 Hz · 50,00 % · 6 s", Profile("b", 75.0, 50.0, 450).description())
        assertEquals("1 pulso a 0,10000 Hz · 50,00 % · 10 s", Profile("c", 0.1, 50.0, 1).description())
    }

    @Test
    fun settingsTheGeneratorRefuses() {
        assertNull(checkSetting(0.1, 0.0, null))
        assertNull(checkSetting(40000.0, 100.0, null))
        assertNotNull(checkSetting(0.05, 50.0, null))
        assertNotNull(checkSetting(40001.0, 50.0, null))
        assertNotNull(checkSetting(10.0, 101.0, null))
        assertNotNull(checkSetting(10.0, 50.0, 0))
        assertNotNull(checkSetting(10.0, 50.0, MAX_BURST_PULSES + 1))
        assertNull(checkSetting(10.0, 50.0, MAX_BURST_PULSES))
        // A burst needs pulses to count: never at 0 or 100 %.
        assertNotNull(checkSetting(10.0, 0.0, 10))
        assertNotNull(checkSetting(10.0, 100.0, 10))
    }

    @Test
    fun onlyTheUserProfilesAreStored() {
        val mine = listOf(Profile("Mío", 12.5, 30.0), Profile("Ráfaga", 75.0, 50.0, 900))
        val json = ProfileCodec.encode(BUILT_IN_PROFILES + mine)
        assertEquals(mine, ProfileCodec.decode(json))
    }

    @Test
    fun brokenStorageDoesNotLoseTheRest() {
        assertEquals(emptyList<Profile>(), ProfileCodec.decode(null))
        assertEquals(emptyList<Profile>(), ProfileCodec.decode("no es json"))
        val json = """[{"name":"Bueno","frequencyHz":5,"dutyPercent":50},{"name":"Roto"}]"""
        assertEquals(listOf(Profile("Bueno", 5.0, 50.0)), ProfileCodec.decode(json))
    }
}
