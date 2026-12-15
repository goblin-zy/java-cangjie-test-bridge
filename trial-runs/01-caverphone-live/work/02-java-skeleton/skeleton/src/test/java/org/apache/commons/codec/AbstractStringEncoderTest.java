/*
 * Licensed to the Apache Software Foundation (ASF) under one or more
 * contributor license agreements.  See the NOTICE file distributed with
 * this work for additional information regarding copyright ownership.
 * The ASF licenses this file to You under the Apache License, Version 2.0
 * (the "License"); you may not use this file except in compliance with
 * the License.  You may obtain a copy of the License at
 *
 *      http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

package org.apache.commons.codec;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.fail;

import java.util.Locale;

import org.junit.jupiter.api.Test;

/**
 */
public abstract class AbstractStringEncoderTest<T extends StringEncoder> {

    protected T stringEncoder = this.createStringEncoder();

    public void checkEncoding(final String expected, final String source) throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    protected void checkEncodings(final String[][] data) throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    protected void checkEncodingVariations(final String expected, final String data[]) throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    protected abstract T createStringEncoder();

    public T getStringEncoder() {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testEncodeEmpty() throws Exception {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testEncodeNull() throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testEncodeWithInvalidObject() throws Exception {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }
    @Test
    public void testLocaleIndependence() throws Exception {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

}
